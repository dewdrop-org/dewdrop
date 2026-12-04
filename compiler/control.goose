recursive fn block_value(hint: i64, allow_guards: bool = false) -> i64 {
    if debug_recording { debug_begin_scope(lexer.current.start); }
    expect("{");
    let limit = bindings.len;
    if allow_guards {
        while at("guard") {
            if current < 0 { fail(token_offset(), "unreachable statement"); }
            guard_statement();
        }
    }
    var tail = -1;
    while !accept("}") {
        if current < 0 { fail(token_offset(), "unreachable statement"); }
        tail = statement(hint);
    }
    resize_bindings(limit);
    if debug_recording { debug_end_scope(lexer.previous.end); }
    tail
}

fn value_join(state: Snapshot) -> i64 {
    let join = new_block();
    snapshot_phis(join, state);
    phi_values.push(add_value(0, join, -1));
    phi_bindings.push(-1);
    blocks[join].phi_count++;
    join
}

fn result_phi(join: i64) -> i64 {
    let item = blocks[join];
    return phi_values[item.phi_first + item.phi_count - 1];
}

fn connect_value(join: i64, state: Snapshot, value: i64, token: i64) {
    let result = result_phi(join);
    if values[result].ty == 0 { values[result].ty = values[value].ty; }
    else { require_type(value, values[result].ty, token); }
    connect_with_result(join, state, value, token);
}

fn join_current(join: i64, state: Snapshot, value: i64, token: i64) {
    let snapshot_at_edge = snapshot(state.count);
    connect_value(join, snapshot_at_edge, value, token);
    saved_values.resize(state.first + state.count);
}

fn single_arm_expression(block_id: i64, value: i64) -> bool {
    if value < 0 || values[value].block_id != block_id { return false; }
    let producer = values[value].definition;
    if producer < 0 || tape[blocks[block_id].end - 1].op != Jump { return false; }
    for index in blocks[block_id].first..(blocks[block_id].end - 1) {
        if index != producer && tape[index].op != Constant { return false; }
    }
    return true;
}

fn shared_arm_expression(yes: i64, no: i64, left: i64, right: i64, token: i64) -> i64 {
    if !single_arm_expression(yes, left) || !single_arm_expression(no, right) { return -1; }
    let a = definition(left);
    let b = definition(right);
    if a.op != b.op || a.a != b.a || a.count != 2 || b.count != 2 || !cse_operation(a.op) { return -1; }
    let first = operand(a, 0);
    let second = operand(a, 1);
    if !integer_type(values[first].ty) { return -1; }
    let x = operand(b, 0);
    let y = operand(b, 1);
    if (first == x && second == y) || (commutative_operation(a.op) && first == y && second == x) {
        return append_instruction(a.op, values[left].ty, [first, second], a.a, 0, token);
    }
    return -1;
}

fn move_instruction_before(index: i64, place: i64, block_id: i64) {
    let node = tape[index];
    let info = instruction_info[index];
    var cursor = index;
    while cursor > place {
        tape[cursor] = tape[cursor - 1];
        let previous = instruction_info[cursor - 1];
        instruction_info[cursor] = previous;
        if previous.result >= 0 { values[previous.result].definition = cursor; }
        cursor--;
    }
    tape[place] = node;
    instruction_info[place] = info;
    if info.result >= 0 {
        values[info.result].definition = place;
        values[info.result].block_id = block_id;
    }
    for item, id in blocks {
        if item.first > place && item.first <= index { blocks[id].first++; }
        if item.end > place && item.end <= index { blocks[id].end++; }
    }
}

fn small_pre_arm(id: i64, entry: i64) -> bool {
    let item = blocks[id];
    let predecessor = predecessors[dominators[id].first_predecessor];
    return predecessor.block_id == entry && predecessor.next < 0 &&
           item.end - item.first <= 12 && tape[item.end - 1].op == Jump;
}

fn pre_arm_product(id: i64, left: i64, right: i64) -> i64 {
    let item = blocks[id];
    for index in item.first..(item.end - 1) {
        let node = tape[index];
        if node.op == Multiply {
            let a = operand(node, 0);
            let b = operand(node, 1);
            if (a == left && b == right) || (a == right && b == left) { return index; }
        }
    }
    return -1;
}

fn hoist_partially_redundant_products() {
    for block_id in blocks.len {
        let item = blocks[block_id];
        if item.first < 0 { continue; }
        let terminal = item.end - 1;
        let branch = tape[terminal];
        if branch.op != Branch || branch.a == branch.b ||
           !small_pre_arm(branch.a, block_id) || !small_pre_arm(branch.b, block_id) { continue; }
        let join = tape[blocks[branch.a].end - 1].a;
        if join != tape[blocks[branch.b].end - 1].a || blocks[join].first <= terminal { continue; }
        let first = dominators[join].first_predecessor;
        let second = predecessors[first].next;
        if second < 0 || predecessors[second].next >= 0 { continue; }
        let next = blocks[join];
        for row in next.first..min(next.end - 1, next.first + 8) {
            let node = tape[row];
            if node.op != Multiply { continue; }
            let left = operand(node, 0);
            let right = operand(node, 1);
            if !integer_type(values[left].ty) ||
               !dominates(values[left].block_id, block_id) || !dominates(values[right].block_id, block_id) { continue; }
            let yes = pre_arm_product(branch.a, left, right);
            let no = pre_arm_product(branch.b, left, right);
            // One product was unconditional at the join. Hoisting puts it
            // on the missing path and also supplies the redundant arm use.
            if (yes < 0) == (no < 0) { continue; }
            let redundant = max(yes, no);
            if redundant <= terminal { continue; }
            move_instruction_before(redundant, terminal, block_id);
            break;
        }
    }
}

recursive fn if_value(hint: i64, token: i64) -> i64 {
    let condition = typed_expression(1, 0, false, false, true);
    let yes = new_block();
    let no = new_block();
    let state = snapshot(bindings.len);
    let join = value_join(state);
    let pattern = accept("is");
    if pattern {
        if debug_recording { debug_begin_scope(token); }
        if condition < 0 { fail(token, "pattern scrutinee has no value"); }
        accept_pattern_test(boolean_value(true, token), no, token);
        read_pattern(condition, no, state.count);
        if accept("&&") {
            let guard_value = typed_expression(2, Bool, false);
            require_type(guard_value, Bool, token);
            require_unchanged_guard(state, token);
            branch(guard_value, yes, no, token);
        } else { plain_jump(yes, token); }
    } else {
        require_type(condition, Bool, token);
        branch(condition, yes, no, token);
    }
    begin_block(yes);
    let yes_tail = block_value(hint);
    let yes_end = lexer.previous.end;
    let has_else = accept("else");
    if current >= 0 {
        let value = if has_else && yes_tail >= 0 { yes_tail } else { unit_value(token) };
        join_current(join, state, value, token);
    }
    resize_bindings(state.count);
    if pattern && debug_recording { debug_end_scope(yes_end); }
    recover(state);
    begin_block(no);
    var no_tail = -1;
    if has_else {
        let expected = if hint != 0 { hint } else { values[result_phi(join)].ty };
        if accept("if") { no_tail = if_value(expected, lexer.previous.start); }
        else { no_tail = block_value(expected); }
    }
    if current >= 0 {
        let value = if no_tail >= 0 { no_tail } else { unit_value(token) };
        join_current(join, state, value, token);
    }
    saved_values.resize(state.first);
    if values[result_phi(join)].ty == 0 { return -1; }
    begin_block(join);
    use_phis(join);
    if !pattern {
        let shared = shared_arm_expression(yes, no, yes_tail, no_tail, token);
        if shared >= 0 { return shared; }
    }
    result_phi(join)
}

fn plain_jump(target: i64, token: i64) {
    append_instruction(Jump, 0, [], target, edge_values.len, token);
}

fn boolean_value(value: bool, token: i64) -> i64 {
    return append_instruction(Constant, Bool, [], if value { 1 } else { 0 }, 0, token);
}

fn require_unchanged_guard(state: Snapshot, token: i64) {
    for index in state.count {
        if bindings[index].value != saved_values[state.first + index] {
            fail(token, "pattern guards cannot assign to outer locals");
        }
    }
}

fn pattern_test(value: i64, token: i64) -> i64 {
    let reject = new_block();
    let state = snapshot(bindings.len);
    let join = value_join(state);
    if debug_recording { debug_begin_scope(token); }
    accept_pattern_test(boolean_value(true, token), reject, token);
    read_pattern(value, reject, state.count);
    resize_bindings(state.count);
    if debug_recording { debug_end_scope(lexer.previous.end); }
    join_current(join, state, boolean_value(true, token), token);
    begin_block(reject);
    join_current(join, state, boolean_value(false, token), token);
    saved_values.resize(state.first);
    begin_block(join);
    use_phis(join);
    result_phi(join)
}

fn logical_rhs(left: i64, conjunction: bool, precedence: i64, soft: bool, token: i64) -> i64 {
    require_type(left, Bool, token);
    let rhs = new_block();
    let short = new_block();
    let state = snapshot(bindings.len);
    let join = value_join(state);
    branch(left, if conjunction { rhs } else { short },
           if conjunction { short } else { rhs }, token);
    begin_block(short);
    join_current(join, state, left, token);
    begin_block(rhs);
    let right = typed_expression(precedence, Bool, soft);
    if current >= 0 {
        require_type(right, Bool, token);
        join_current(join, state, right, token);
    }
    saved_values.resize(state.first);
    begin_block(join);
    use_phis(join);
    result_phi(join)
}

fn accept_pattern_test(condition: i64, reject: i64, token: i64) {
    let matched = new_block();
    branch(condition, matched, reject, token);
    begin_block(matched);
}

fn wildcard_token(token: i64) -> bool {
    let word = spelling(token);
    return word.len > 0 && word[0] == '_';
}

fn bind_pattern(token: i64, value: i64, scope: i64) {
    if wildcard_token(token) { return; }
    if reserved(token) { fail(token, "reserved pattern binding"); }
    for index in scope..bindings.len {
        if spelling(bindings[index].name) == spelling(token) { fail(token, "duplicate pattern binding"); }
    }
    push_binding(Binding { name: token, value: value, mutable: false });
}

// -2 covers the whole input. A nonnegative value covers one complete enum
// variant. -1 indicates a test that covers only part of its input.
recursive fn read_pattern(value: i64, reject: i64, scope: i64, shared_tag: i64 = -1) -> i64 {
    let token = token_offset();
    let ty = values[value].ty;
    if at_number() || at("-") || at("true") || at("false") || lexer.current.kind == CharLiteral {
        let literal = unary(ty, false);
        require_type(literal, ty, token);
        let test = append_instruction(Equal, Bool, [value, literal], 0, 0, token);
        accept_pattern_test(test, reject, token);
        if ty == Bool { return if spelling(token) == "true" { 1 } else { 0 }; }
        return -1;
    }
    if accept("(") {
        if accept(")") {
            if ty != Unit { fail(token, "expected a Unit pattern"); }
            return -2;
        }
        if !product_type(ty) { fail(token, "product pattern requires a product value"); }
        let form = shape_forms[shapes[ty - CompositeBase].first];
        let complete = tuple_pattern(value, form, reject, scope, token);
        return if complete { -2 } else { -1 };
    }
    let identifier = name();
    if wildcard_token(identifier) { return -2; }
    let first_byte = source_byte(identifier);
    if (integer_type(ty) || ty == Bool) && first_byte >= 'A' && first_byte <= 'Z' {
        let cid = const_named(identifier);
        if cid < 0 { fail(identifier, "unknown constant in match pattern"); }
        let cdecl = const_decls[cid];
        if cdecl.ty != ty { fail(identifier, "constant pattern type mismatch"); }
        let literal = scalar_constant(cdecl.ty, cdecl.bits, identifier);
        let test = append_instruction(Equal, Bool, [value, literal], 0, 0, identifier);
        accept_pattern_test(test, reject, identifier);
        if ty == Bool { return if cdecl.bits != 0 { 1 } else { 0 }; }
        return -1;
    }
    if !shape_type(ty) || shapes[ty - CompositeBase].declaration < 0 {
        bind_pattern(identifier, value, scope);
        return -2;
    }
    let shape = shapes[ty - CompositeBase];
    let declaration = aggregate_decls[shape.declaration];
    if declaration.kind == Structure {
        if !at("{") {
            bind_pattern(identifier, value, scope);
            return -2;
        }
        if spelling(identifier) != spelling(declaration.name) { fail(identifier, "wrong struct pattern type"); }
        if shape.array_wrapper { fail(identifier, "use field access on an array wrapper"); }
        let complete = field_pattern(value, shape_forms[shape.first], reject, scope, token);
        return if complete { -2 } else { -1 };
    }
    let qualified = accept("::");
    if qualified && spelling(identifier) != spelling(declaration.name) {
        fail(identifier, "wrong enum pattern type");
    }
    let variant = if qualified { name() } else { identifier };
    var tag = -1;
    for index in shape.count {
        if spelling(shape_forms[shape.first + index].name) == spelling(variant) { tag = index; break; }
    }
    if tag < 0 {
        let first = spelling(variant)[0];
        if qualified || at("(") || at("{") || (first >= 'A' && first <= 'Z') {
            fail(variant, "unknown enum variant");
        }
        bind_pattern(identifier, value, scope);
        return -2;
    }
    if shape.newtype_repr != 0 {
        let form = shape_forms[shape.first + tag];
        let field = shape_fields[form.first];
        let inner = append_instruction(Rebrand, field.ty, [value], 0, 0, token);
        var complete = true;
        if form.kind == TupleVariant {
            expect("(");
            if !accept("...") {
                if read_pattern(inner, reject, scope) != -2 { complete = false; }
            }
            accept(",");
            expect(")");
        } else {
            expect("{");
            var matched_field = false;
            var rest = false;
            while !accept("}") {
                if accept("...") {
                    if rest { fail(lexer.previous.start, "duplicate rest pattern"); }
                    rest = true;
                } else {
                    let field_token = name();
                    if spelling(field_token) != spelling(field.name) { fail(field_token, "unknown struct field"); }
                    if matched_field { fail(field_token, "duplicate pattern field"); }
                    matched_field = true;
                    if accept(":") {
                        if read_pattern(inner, reject, scope) != -2 { complete = false; }
                    } else { bind_pattern(field_token, inner, scope); }
                }
                item_end();
            }
            if !rest && !matched_field { fail(token, "struct pattern is missing a field"); }
        }
        return if complete { -2 } else { -1 };
    }
    let actual = if shared_tag >= 0 { shared_tag } else { load_slot(value, 0, Int, token) };
    let expected = constant(tag, token);
    let test = append_instruction(Equal, Bool, [actual, expected], 0, 0, token);
    accept_pattern_test(test, reject, token);
    let form = shape_forms[shape.first + tag];
    var complete = true;
    if form.kind == TupleVariant {
        expect("(");
        complete = tuple_pattern(value, form, reject, scope, token);
    } else if form.kind == NamedVariant {
        complete = field_pattern(value, form, reject, scope, token);
    }
    return if complete { tag } else { -1 };
}

fn tuple_pattern(value: i64, form: ShapeForm, reject: i64, scope: i64, token: i64) -> bool {
    var complete = true;
    var index = 0;
    while !at(")") {
        if accept("...") { index = form.count; accept(","); break; }
        if index >= form.count { fail(token_offset(), "too many tuple pattern items"); }
        let field = shape_fields[form.first + index];
        if read_pattern(load_member(value, field, token), reject, scope) != -2 { complete = false; }
        index++;
        if !accept(",") { break; }
    }
    if index != form.count { fail(token, "tuple pattern is missing a payload item"); }
    expect(")");
    complete
}

fn field_pattern(value: i64, form: ShapeForm, reject: i64, scope: i64, token: i64) -> bool {
    expect("{");
    var seen: bool[256] = [false; 256];
    var count = 0;
    var complete = true;
    var rest = false;
    while !accept("}") {
        if accept("...") {
            if rest { fail(lexer.previous.start, "duplicate rest pattern"); }
            rest = true;
        } else {
            let field_token = name();
            let slot = shape_named_field(form, field_token);
            if seen[slot - form.first] { fail(field_token, "duplicate pattern field"); }
            seen[slot - form.first] = true;
            count++;
            let member = load_member(value, shape_fields[slot], field_token);
            if accept(":") {
                if read_pattern(member, reject, scope) != -2 { complete = false; }
            } else { bind_pattern(field_token, member, scope); }
        }
        item_end();
    }
    if !rest && count != form.count { fail(token, "struct pattern is missing a field"); }
    complete
}

struct PatternChoices { otherwise: i64, all: bool, covered: bool[256] }
var alternative_names: i64[>..<] = [];

fn remember_alternative(join: i64, scope: i64) {
    let first = phi_values.len;
    blocks[join].phi_first = first;
    for index in scope..bindings.len {
        let binding = bindings[index];
        alternative_names.push(binding.name);
        phi_values.push(add_value(values[binding.value].ty, join, -1));
        phi_bindings.push(index);
    }
    blocks[join].phi_count = phi_values.len - first;
}

fn connect_alternative(join: i64, names: i64, scope: i64, token: i64) {
    let target = blocks[join];
    if bindings.len - scope != target.phi_count { fail(token, "alternatives must bind the same names"); }
    let start = edge_values.len;
    for index in target.phi_count {
        let entry = bound_name(alternative_names[names + index]);
        if entry < scope { fail(token, "alternatives must bind the same names"); }
        let match_value = bindings[entry].value;
        require_type(match_value, values[phi_values[target.phi_first + index]].ty, token);
        edge_values.push(match_value);
    }
    append_instruction(Jump, 0, [], join, start, token, target.phi_count);
}

fn pattern_choices(value: i64, scope: i64, token: i64, shared_tag: i64) -> PatternChoices {
    var result = PatternChoices { otherwise: new_block(), all: false, covered: [false; 256] };
    let names = alternative_names.len;
    var join = -1;
    while true {
        let at_pattern = token_offset();
        accept_pattern_test(boolean_value(true, at_pattern), result.otherwise, at_pattern);
        let coverage = read_pattern(value, result.otherwise, scope, shared_tag);
        if coverage == -2 { result.all = true; }
        if coverage >= 0 {
            let ty = values[value].ty;
            let unit = enum_type(ty) &&
                shape_forms[shapes[ty - CompositeBase].first + coverage].kind == UnitVariant;
            // Complete payload alternatives may bind the same variant through
            // different fields. A repeated unit/Bool alternative is necessarily
            // identical and cannot contribute a different binding.
            if result.covered[coverage] && (ty == Bool || unit) {
                fail(at_pattern, "duplicate pattern alternative");
            }
            result.covered[coverage] = true;
        }
        let alternative = accept(",");
        if join < 0 {
            if !alternative { return result; }
            join = new_block();
            remember_alternative(join, scope);
        }
        connect_alternative(join, names, scope, token);
        resize_bindings(scope);
        if !alternative { break; }
        if result.all { fail(token_offset(), "unreachable pattern alternative"); }
        begin_block(result.otherwise);
        result.otherwise = new_block();
    }
    begin_block(join);
    let target = blocks[join];
    for index in target.phi_count {
        push_binding(Binding { name: alternative_names[names + index],
                               value: phi_values[target.phi_first + index], mutable: false });
    }
    alternative_names.resize(names);
    result
}

fn shared_parameter_tag(value: i64) -> i64 {
    let ty = values[value].ty;
    let index = values[value].definition;
    if !enum_type(ty) || index < 0 || tape[index].op != Parameter || lexer.current.kind != Identifier { return -1; }
    let shape = shapes[ty - CompositeBase];
    if shape.count < 2 { return -1; }
    // Start at a variant test that would read the tag on every path.
    // An enum parameter is a value snapshot even across a guard call.
    let first = token_text(lexer.current);
    let declaration = aggregate_decls[shape.declaration];
    if token_matches(lexer.next, "::") {
        if first == spelling(declaration.name) { return load_slot(value, 0, Int, token_offset()); }
    } else {
        for slot in shape.count {
            if first == spelling(shape_forms[shape.first + slot].name) {
                return load_slot(value, 0, Int, token_offset());
            }
        }
    }
    return -1;
}

struct ScalarMatchCase { key: i64, value: i64 }

fn scalar_match_literal() -> i64 {
    if lexer.current.kind != Number { return -1; }
    let word = token_text(lexer.current);
    var value = 0;
    var index = 0;
    while index < word.len && digit(word[index]) {
        value = value * 10 + word[index] - 48;
        if value > 4294967295 { return -1; }
        index++;
    }
    if index == 0 || (index < word.len && word[index..] != "u32") { return -1; }
    advance_token();
    return value;
}

fn scalar_match_cases(cases: ScalarMatchCase[..16]&) -> i64 {
    while !at("_") {
        let key = scalar_match_literal();
        if key < 0 || cases.len == 16 || (cases.len != 0 && key <= cases[cases.len - 1].key) ||
           !accept("=>") { return -1; }
        let value = scalar_match_literal();
        if value < 0 || (!accept(";") && !new_line()) { return -1; }
        cases.push(ScalarMatchCase { key: key, value: value });
    }
    if cases.len < 3 { return -1; }
    advance_token();
    if !accept("=>") { return -1; }
    let value = scalar_match_literal();
    if value < 0 { return -1; }
    accept(";");
    return if accept("}") { value } else { -1 };
}

recursive fn scalar_match_tree(value: i64, cases: const ScalarMatchCase[:], fallback: i64,
                              join: i64, state: Snapshot, token: i64) {
    let middle = cases.len / 2;
    let leaf = cases.len == 1;
    let key = constant(cases[middle].key, token);
    let condition = append_instruction(Equal, Bool, [value, key], 0, 0, token);
    let hit = new_block();
    let miss = if leaf { fallback } else { new_block() };
    append_instruction(Branch, 0, [condition], hit, miss, token);
    begin_block(hit);
    join_current(join, state, constant(cases[middle].value, token), token);
    if leaf { return; }
    begin_block(miss);
    if middle + 1 == cases.len {
        scalar_match_tree(value, cases[..middle], fallback, join, state, token);
        return;
    }
    let lower = append_instruction(Less, Bool, [value, key], 0, 0, token);
    let left = new_block();
    let right = new_block();
    append_instruction(Branch, 0, [lower], left, right, token);
    begin_block(left);
    scalar_match_tree(value, cases[..middle], fallback, join, state, token);
    begin_block(right);
    scalar_match_tree(value, cases[middle + 1..], fallback, join, state, token);
}

fn dense_match_width(cases: const ScalarMatchCase[:]) -> i64 {
    var affine = true;
    var occupied = cases[0].value;
    for index in 1..cases.len {
        let item = cases[index];
        if item.key - cases[0].key != index { return -1; }
        affine = affine && item.value - cases[0].value == index;
        occupied |= item.value;
    }
    if affine { return 0; }
    var width = 1;
    while occupied >> width != 0 { width++; }
    return if width * cases.len <= 64 { width } else { -1 };
}

fn dense_match_switch(value: i64, cases: const ScalarMatchCase[:], fallback: i64, token: i64) -> i64 {
    if native_target || definition(value).op == Constant { return -1; }
    let first = cases[0].key;
    let span = cases[cases.len - 1].key - first + 1;
    if span > 16 || span > 2 * cases.len { return -1; }
    var entries = [fallback; 16];
    for item in cases { entries[item.key - first] = item.value; }
    let table = dense_match_tables.len;
    dense_match_tables.push(DenseMatchTable { count: span, fallback: fallback, cases: entries });
    let index = append_instruction(Subtract, Int, [value, constant(first, token)], 0, 0, token);
    return append_instruction(DenseMatch, Int, [index], table, 0, token);
}

fn dense_match(value: i64, cases: const ScalarMatchCase[:], width: i64,
               join: i64, state: Snapshot, token: i64) -> i64 {
    let first = constant(cases[0].key, token);
    let index = append_instruction(Subtract, Int, [value, first], 0, 0, token);
    let size = constant(cases.len, token);
    let valid = append_instruction(Less, Bool, [index, size], 0, 0, token);
    let hit = new_block();
    let fallback = new_block();
    append_instruction(Branch, 0, [valid], hit, fallback, token);
    begin_block(hit);
    var result = -1;
    if width == 0 {
        result = append_instruction(Add, Int, [index, constant(cases[0].value, token)], 0, 0, token);
    } else {
        // The range check bounds the variable shift to the chosen packed field.
        var packed = 0 as u64;
        for item, slot in cases { packed |= (item.value as u64) << (slot * width); }
        let factor = constant(width, token);
        let shift = append_instruction(Multiply, Int, [index, factor], 0, 0, token);
        let widened = append_instruction(Join64, UInt64, [shift, constant(0, token)], 0, 0, token);
        let table = scalar_constant(UInt64, packed, token);
        let entry = append_instruction(ShiftRight, UInt64, [table, widened], 0, 0, token);
        let lower = append_instruction(ExtractLow32, Int, [entry], 0, 0, token);
        result = append_instruction(BitAnd, Int, [lower, constant((1 << width) - 1, token)], 0, 0, token);
    }
    join_current(join, state, result, token);
    return fallback;
}

recursive fn match_value(hint: i64, token: i64) -> i64 {
    let value = expression(1);
    if value < 0 { fail(token, "match scrutinee does not return a value"); }
    let ty = values[value].ty;
    let state = snapshot(bindings.len);
    var covered: bool[256] = [false; 256];
    var total = 0;
    let form_count = if enum_type(ty) { shapes[ty - CompositeBase].count }
                     else if ty == Bool { 2 }
                     else { 0 };
    var catch_all = false;
    expect("{");
    // A complete scan proves there are no overlapping labels, guards or
    // arm effects before choosing a different test order.
    if ty == Int && hint == Int && lexer.current.kind == Number {
        let saved = lexer;
        var cases: ScalarMatchCase[..16] = [];
        let default_value = scalar_match_cases(cases);
        if default_value >= 0 {
            let width = dense_match_width(cases[..]);
            if width < 0 {
                let selected = dense_match_switch(value, cases[..], default_value, token);
                if selected >= 0 { saved_values.resize(state.first); return selected; }
            }
            let join = value_join(state);
            let fallback = if width >= 0 { dense_match(value, cases[..], width, join, state, token) }
                           else {
                               let miss = new_block();
                               scalar_match_tree(value, cases[..], miss, join, state, token);
                               miss
                           };
            begin_block(fallback);
            join_current(join, state, constant(default_value, token), token);
            saved_values.resize(state.first);
            begin_block(join);
            use_phis(join);
            return result_phi(join);
        }
        lexer = saved;
    }
    let join = value_join(state);
    let shared_tag = shared_parameter_tag(value);
    while !accept("}") {
        let at_arm = token_offset();
        if catch_all || (form_count > 0 && total == form_count) { fail(at_arm, "unreachable match arm"); }
        if debug_recording { debug_begin_scope(at_arm); }
        let patterns = pattern_choices(value, state.count, at_arm, shared_tag);
        let reject = patterns.otherwise;
        if accept("if") {
            let guard_value = expression(1);
            require_type(guard_value, Bool, at_arm);
            require_unchanged_guard(state, at_arm);
            accept_pattern_test(guard_value, reject, at_arm);
        } else {
            catch_all = patterns.all;
            for index in form_count {
                if !patterns.covered[index] { continue; }
                if covered[index] { fail(at_arm, "variant already covered"); }
                covered[index] = true;
                total++;
            }
        }
        expect("=>");
        let expected = if hint == 0 { values[result_phi(join)].ty } else { hint };
        var tail = -1;
        if at("{") { tail = block_value(expected); }
        else if at("return") { statement(expected); }
        else {
            if debug_recording { debug_event(DebugStatement, token_offset()); }
            tail = typed_expression(1, expected, false);
        }
        if current >= 0 {
            let result = if tail >= 0 { tail } else { unit_value(at_arm) };
            join_current(join, state, result, at_arm);
        }
        item_end();
        resize_bindings(state.count);
        if debug_recording { debug_end_scope(lexer.previous.end); }
        recover(state);
        begin_block(reject);
    }
    if !catch_all && (form_count == 0 || total != form_count) && !empty_enum(ty) {
        fail(token, "non-exhaustive match");
    }
    append_instruction(Unreachable, 0, [], 0, 0, token);
    saved_values.resize(state.first);
    if values[result_phi(join)].ty == 0 { return -1; }
    begin_block(join);
    use_phis(join);
    result_phi(join)
}

fn empty_enum(ty: i64) -> bool {
    return enum_type(ty) && shapes[ty - CompositeBase].count == 0;
}

fn for_statement(token: i64) {
    let item = name();
    expect("in");
    let collection = expression(1);
    if collection < 0 { fail(token, "iterable has no value"); }
    let iterable = open_array(collection, token);
    let element = array_element(values[iterable].ty);
    if element == 0 { fail(token, "for requires a scalar array"); }
    let length = call(array_length(element), Int, [iterable], token);
    let outer = bindings.len;
    push_binding(Binding { name: -1, value: constant(0, token), mutable: true });
    let state = snapshot(bindings.len);
    let head = new_block();
    let body = new_block();
    let latch = new_block();
    let stop = new_block();
    let done = new_block();
    snapshot_phis(head, state);
    snapshot_phis(latch, state);
    snapshot_phis(done, state);
    connect(head, state, token);
    begin_block(head);
    use_phis(head);
    let index = bindings[outer].value;
    let more = append_instruction(Less, Bool, [index, length], 0, 0, token);
    branch(more, body, stop, token);
    begin_block(stop);
    connect(done, snapshot(state.count), token);
    saved_values.resize(state.first + state.count);
    begin_block(body);
    let value = call(array_get(element), element, [iterable, index], token);
    if debug_recording { debug_begin_scope(token); }
    bind_pattern(item, value, state.count);
    loops.push(Loop { header: latch, leave: done, bindings: state.count });
    block_value(0);
    loops.resize(loops.len - 1);
    resize_bindings(state.count);
    if debug_recording { debug_end_scope(lexer.previous.end); }
    if current >= 0 { connect(latch, snapshot(state.count), token); }
    saved_values.resize(state.first + state.count);
    if blocks[latch].inbound > 0 {
        begin_block(latch);
        use_phis(latch);
        let previous = bindings[outer].value;
        let one = constant(1, token);
        bindings[outer].value = append_instruction(Add, Int, [previous, one], 0, 0, token);
        connect(head, snapshot(state.count), token);
    }
    saved_values.resize(state.first);
    begin_block(done);
    use_phis(done);
    resize_bindings(outer);
}
