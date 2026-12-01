let DebugStatement = 0;
let DebugInitialize = 1;
let DebugAssign = 2;
let DebugMerge = 3;
let DebugLifetimeEnd = 4;
let DebugCall = 5;
let DebugReturn = 6;
let DebugInlineEnter = 7;
let DebugInlineExit = 8;

struct DebugFunction {
    routine: i64,
    first_scope: i64,
    first_event: i64,
    first_binding: i64,
    declaration: i64,
    end: i64
}

struct DebugScope {
    parent: i64,
    first: i64,
    end: i64,
    retired: bool = false
}

struct DebugBinding {
    scope: i64,
    first: i64,
    end: i64,
    initialized_at: i64,
    ty: i64,
    parameter: bool,
    mutable: bool,
    retired: bool = false
}

struct DebugEvent {
    kind: i64,
    scope: i64,
    first: i64,
    end: i64,
    block_id: i64,
    instruction: i64,
    binding: i64 = -1,
    value: i64 = -1,
    callee: i64 = -1,
    retired: bool = false
}

var debug_functions: DebugFunction[>..] = [];
var debug_scopes: DebugScope[>..] = [];
var debug_bindings: DebugBinding[>..] = [];
var debug_events: DebugEvent[>..] = [];
var debug_active_bindings: i64[>..<] = [];
var debug_scope = -1;
var debug_recording = false;

fn debug_begin_scope(first: i64) {
    let scope = debug_scopes.len;
    debug_scopes.push(DebugScope { parent: debug_scope, first: first, end: first });
    debug_scope = scope;
}

fn debug_end_scope(end: i64) {
    debug_scopes[debug_scope].end = end;
    debug_scope = debug_scopes[debug_scope].parent;
}

fn debug_begin_function(routine: i64, signature: Signature) {
    debug_functions.push(DebugFunction {
        routine: routine, first_scope: debug_scopes.len, first_event: debug_events.len,
        first_binding: debug_bindings.len, declaration: signature.name, end: signature.body_end
    });
    debug_begin_scope(signature.name);
}

fn debug_event(kind: i64, first: i64, binding: i64 = -1, value: i64 = -1) -> i64 {
    let id = debug_events.len;
    debug_events.push(DebugEvent {
        kind: kind, scope: debug_scope, first: first, end: first, block_id: current,
        instruction: tape.len, binding: binding, value: value
    });
    return id;
}

fn debug_bind(item: Binding, parameter: bool) {
    var id = -1;
    if item.name >= 0 {
        id = debug_bindings.len;
        let file = debug_sources[debug_source_file(item.name)];
        let name = lexeme(item.name, file.end);
        let initialized_at = if parameter { name.end } else { lexer.previous.end };
        debug_bindings.push(DebugBinding {
            scope: debug_scope, first: item.name, end: name.end,
            initialized_at: initialized_at, ty: values[item.value].ty, parameter: parameter, mutable: item.mutable
        });
        debug_event(DebugInitialize, initialized_at, id, item.value);
    }
    debug_active_bindings.push(id);
}

fn debug_binding_event(kind: i64, index: i64, position: i64, value: i64 = -1) {
    let id = debug_active_bindings[index];
    if id >= 0 { debug_event(kind, position, id, value); }
}

fn debug_call(token: i64, routine: i64) {
    let event = debug_event(DebugCall, token);
    debug_events[event].end = max(token, lexer.current.end);
    debug_events[event].callee = routine;
}

fn debug_inline_event(kind: i64, token: i64, routine: i64) {
    let event = debug_event(kind, token);
    debug_events[event].callee = routine;
}

fn verify_debug_span(first: i64, end: i64) {
    let start = debug_source_location(first);
    invariant(start.file >= 0 && end >= first && debug_source_file(end) == start.file);
}

fn verify_debug_function() {
    invariant(debug_scope == -1 && debug_active_bindings.len == 0);
    let function = debug_functions[debug_functions.len - 1];
    invariant(function.routine >= 0 && function.routine < functions.len);
    verify_debug_span(function.declaration, function.end);
    for id in function.first_scope..debug_scopes.len {
        let item = debug_scopes[id];
        if item.retired { continue; }
        verify_debug_span(item.first, item.end);
        if item.parent >= 0 {
            invariant(item.parent >= function.first_scope && item.parent < id);
            let parent = debug_scopes[item.parent];
            invariant(parent.first <= item.first && item.end <= parent.end);
        }
    }
    for id in function.first_binding..debug_bindings.len {
        let binding = debug_bindings[id];
        if binding.retired { continue; }
        verify_debug_span(binding.first, binding.end);
        invariant(binding.scope >= function.first_scope && binding.scope < debug_scopes.len && binding.ty > 0);
    }
    for id in function.first_event..debug_events.len {
        let event = debug_events[id];
        if event.retired { continue; }
        verify_debug_span(event.first, event.end);
        invariant(event.scope >= function.first_scope && event.scope < debug_scopes.len);
        invariant(event.instruction <= tape.len && event.block_id < blocks.len);
        if event.binding >= 0 {
            invariant(event.binding >= function.first_binding && event.binding < debug_bindings.len);
        }
        invariant(event.value < values.len);
        invariant(event.callee < functions.len);
        if event.binding >= 0 && event.value >= 0 {
            invariant(values[event.value].ty == debug_bindings[event.binding].ty);
        }
    }
}
