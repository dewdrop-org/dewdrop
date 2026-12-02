import wasm_encoder;

struct WasmSourceRow { pc: i64, location: DebugSourceLocation, first: i64, end: i64 }
struct WasmSourceRoutine {
    name: i64 = -1,
    first: i64 = 0,
    end: i64 = 0,
    first_binding: i64 = 0,
    end_binding: i64 = 0
}
struct WasmSourceBinding { binding: DebugBinding, home: i64 }

var wasm_source_rows: WasmSourceRow[>..] = [];
var wasm_source_routines: WasmSourceRoutine[>..] = [];
var wasm_source_heads: i64[>..<] = [];
var wasm_source_next: i64[>..<] = [];
var wasm_source_payload: u8[>..] = [];
var wasm_source_bindings: WasmSourceBinding[>..] = [];
var wasm_source_active: i64[>..] = [];
var wasm_source_homes: i64[>..<] = [];

fn wasm_source_binding_type(ty: i64) -> bool {
    let _, width, _ = native_debug_type(ty);
    return width > 0 && width <= 8;
}

fn wasm_source_write_event(event: DebugEvent) -> bool {
    return event.kind == DebugInitialize || event.kind == DebugAssign || event.kind == DebugMerge;
}

fn wasm_source_begin(id: i64) {
    let function = debug_functions[debug_functions.len - 1];
    invariant(function.routine == id);
    while wasm_source_routines.len <= id { wasm_source_routines.push(WasmSourceRoutine {}); }
    wasm_source_routines[id] = WasmSourceRoutine { name: function.declaration, first: wasm_source_rows.len };
    wasm_source_heads.resize(0);
    wasm_source_heads.resize(tape.len + 1, -1);
    wasm_source_next.resize(0);
    wasm_source_next.resize(debug_events.len - function.first_event, -1);
    var index = debug_events.len;
    while index > function.first_event {
        index--;
        let event = debug_events[index];
        if event.kind != DebugStatement && !(wasm_value_debug() && wasm_source_write_event(event)) { continue; }
        let local = index - function.first_event;
        wasm_source_next[local] = wasm_source_heads[event.instruction];
        wasm_source_heads[event.instruction] = local;
    }
}

fn wasm_source_note_uses() {
    let function = debug_functions[debug_functions.len - 1];
    for index in function.first_event..debug_events.len {
        let event = debug_events[index];
        if !wasm_source_write_event(event) || event.binding < 0 || event.value < 0 || event.block_id < 0 ||
           wasm_block_numbers[event.block_id] < 0 || !wasm_source_binding_type(debug_bindings[event.binding].ty) { continue; }
        let value = canonical_value(event.value);
        if live_values[value] || wasm_direct(value) { note_wasm_use(value, event.block_id, event.instruction); }
    }
}

fn wasm_source_plan_homes(id: i64, params: i64) {
    let function = debug_functions[debug_functions.len - 1];
    wasm_source_homes.resize(0);
    wasm_source_homes.resize(debug_bindings.len - function.first_binding, -1);
    wasm_source_routines[id].first_binding = wasm_source_bindings.len;
    for index in function.first_binding..debug_bindings.len {
        let binding = debug_bindings[index];
        if !wasm_source_binding_type(binding.ty) { continue; }
        var home = -1;
        if binding.parameter {
            let routine = functions[id];
            for slot in routine.parameter_count {
                if routine.parameter_names[slot] == binding.first { home = slot; break; }
            }
        }
        if binding.parameter && home < 0 { continue; }
        wasm_source_homes[index - function.first_binding] = wasm_source_bindings.len;
        if home < 0 {
            home = params + wasm_local_types.len;
            wasm_local_types.push(wasm_type(binding.ty));
        }
        wasm_source_bindings.push(WasmSourceBinding { binding: binding, home: home });
    }
    wasm_source_routines[id].end_binding = wasm_source_bindings.len;
}

fn wasm_source_at(instruction: i64, block_id: i64) {
    let function = debug_functions[debug_functions.len - 1];
    var cursor = wasm_source_heads[instruction];
    while cursor >= 0 {
        let event = debug_events[function.first_event + cursor];
        cursor = wasm_source_next[cursor];
        if event.block_id != block_id { continue; }
        if wasm_source_write_event(event) {
            if event.binding >= 0 && event.value >= 0 {
                let home = wasm_source_homes[event.binding - function.first_binding];
                let value = canonical_value(event.value);
                if home >= 0 && !wasm_source_bindings[home].binding.parameter &&
                   (live_values[value] || wasm_direct(value)) {
                    wasm_value(value);
                    local_set(wasm_source_bindings[home].home);
                }
            }
            continue;
        }
        let location = debug_source_location(event.first);
        invariant(location.file >= 0 && location.line > 0 && location.column > 0);
        let first = wasm_source_active.len;
        let routine = wasm_source_routines[function.routine];
        for index in routine.first_binding..routine.end_binding {
            let binding = wasm_source_bindings[index].binding;
            let scope = debug_scopes[binding.scope];
            if event.first >= binding.initialized_at && event.first >= scope.first && event.first < scope.end {
                wasm_source_active.push(index - routine.first_binding);
            }
        }
        wasm_source_rows.push(WasmSourceRow { pc: wasm_body.len, location: location,
                                              first: first, end: wasm_source_active.len });
    }
}

fn wasm_source_word(value: i64) { invariant(uleb(wasm_source_payload, value)); }

fn wasm_source_header() {
    wasm_encode::name(wasm_source_payload, "dew.debug.sources");
    wasm_source_word(if wasm_value_debug() { 4 } else { 1 });
    wasm_source_word(debug_sources.len);
    for source in debug_sources {
        let display = source.display;
        wasm_encode::name(wasm_source_payload, debug_source_paths[display.first..(display.first + display.length)]);
        little(wasm_source_payload, source.fingerprint as! i64, 8);
    }
    var count = 0;
    for routine, id in functions {
        if routine.kind >= Private && retained_routines[id] { count++; }
    }
    wasm_source_word(count);
}

fn wasm_source_function(id: i64, body: WasmBodyRecord) {
    let routine = wasm_source_routines[id];
    let declaration = debug_source_location(routine.name);
    wasm_source_word(wasm_map[id]);
    wasm_encode::name(wasm_source_payload, spelling(routine.name));
    wasm_source_word(declaration.file);
    wasm_source_word(declaration.line);
    let full = wasm_value_debug();
    if full {
        wasm_source_word(routine.end_binding - routine.first_binding);
        for index in routine.first_binding..routine.end_binding {
            let item = wasm_source_bindings[index];
            let binding = item.binding;
            let name, width, encoding = native_debug_type(binding.ty);
            let source = debug_source_location(binding.first);
            wasm_encode::name(wasm_source_payload, spelling(binding.first));
            wasm_encode::name(wasm_source_payload, if encoding == 256 { "handle" } else { name });
            wasm_source_word(item.home);
            wasm_source_word(wasm_type(binding.ty));
            wasm_source_word(width);
            wasm_source_word(encoding);
            wasm_source_word(source.file);
            wasm_source_word(source.line);
            wasm_source_word(if binding.parameter { 1 } else { 0 });
            wasm_source_word(if encoding == 256 { native_debug_layout_id(binding.ty) } else { 0 });
        }
    }
    wasm_source_word(routine.end - routine.first);
    var call = body.calls;
    var extra = 0;
    for index in routine.first..routine.end {
        let row = wasm_source_rows[index];
        // Each call initially reserves one byte for its unresolved function index.
        while call < body.call_end && wasm_calls[call].offset < row.pc {
            var target = wasm_map[wasm_calls[call].routine];
            while target >= 128 { target >>= 7; extra++; }
            call++;
        }
        wasm_source_word(row.pc + extra);
        wasm_source_word(row.location.file);
        wasm_source_word(row.location.line);
        wasm_source_word(row.location.column);
        if full {
            wasm_source_word(row.end - row.first);
            for active in row.first..row.end { wasm_source_word(wasm_source_active[active]); }
        }
    }
    if full {
        wasm_source_word(0);  // Goose does not implement scoped tasks.
        let first = native_debug_payload.len;
        for index in routine.first_binding..routine.end_binding {
            native_debug_shape(wasm_source_bindings[index].binding.ty);
        }
        for at in first..native_debug_payload.len { wasm_source_payload.push(native_debug_payload[at]); }
        byte(wasm_source_payload, 0);
    }
}
