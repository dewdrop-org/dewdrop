struct GenericRoutine {
    declaration: Signature, names: i64[6], count: i64
}
struct Specialization { generic: i64, context: ResolveContext, routine: i64 }

var generic_routines: GenericRoutine[>..] = [];
var specializations: Specialization[>..] = [];
var active_types = ResolveContext { names: [0; 6], types: [0; 6], count: 0 };

fn type_parameter_list() -> ResolveContext {
    var result = no_type_bindings();
    if !accept("<") { return result; }
    while true {
        if result.count == 6 { fail(token_offset(), "at most six type parameters"); }
        let parameter = name();
        if reserved(parameter) { fail(parameter, "reserved type parameter"); }
        for index in result.count {
            if spelling(result.names[index]) == spelling(parameter) { fail(parameter, "duplicate type parameter"); }
        }
        result.names[result.count] = parameter;
        result.count++;
        if !accept(",") || at(">") { break; }
    }
    expect(">");
    result
}

fn generic_named(token: i64) -> i64 {
    return declaration_index(token, GenericDeclaration);
}

fn type_binding(token: i64, context: ResolveContext) -> i64 {
    for index in context.count {
        if spelling(context.names[index]) == spelling(token) { return index; }
    }
    -1
}

recursive fn known_type(type_index: i64, context: ResolveContext) -> bool {
    let syntax = type_spellings[type_index];
    let binding = type_binding(syntax.token, context);
    if binding >= 0 { return context.types[binding] > 0; }
    for child in syntax.count {
        if !known_type(syntax.arguments[child], context) { return false; }
    }
    true
}

fn expected_type(type_index: i64, context: ResolveContext) -> i64 {
    return if known_type(type_index, context) { resolve_type(type_index, context) } else { 0 };
}

struct InferenceAlias { declaration: i64, syntax: i64, parent: i64 }

recursive fn infer_type_pattern(type_index: i64, concrete: i64, context: ResolveContext&, token: i64,
                                aliases: InferenceAlias[>..<]&, frame: i64) {
    let syntax = type_spellings[type_index];
    if frame >= 0 {
        let alias = aliases[frame];
        let declaration = aggregate_decls[alias.declaration];
        for index in declaration.parameter_count {
            if spelling(declaration.parameters[index]) != spelling(syntax.token) { continue; }
            if syntax.count != 0 { fail(syntax.token, "type parameter cannot take arguments"); }
            infer_type_pattern(type_spellings[alias.syntax].arguments[index], concrete, context, token,
                               aliases, alias.parent);
            return;
        }
    }
    let binding = if frame < 0 { type_binding(syntax.token, context) } else { -1 };
    if binding >= 0 {
        if syntax.count != 0 { fail(syntax.token, "type parameter cannot take arguments"); }
        if context.types[binding] != 0 && context.types[binding] != concrete {
            fail(token, "conflicting generic arguments");
        }
        context.types[binding] = concrete;
        return;
    }
    if spelling(syntax.token) == "(" && product_type(concrete) {
        let form = shape_forms[shapes[concrete - CompositeBase].first];
        if form.count != syntax.count { fail(token, "wrong product arity"); }
        for index in syntax.count {
            infer_type_pattern(syntax.arguments[index], shape_fields[form.first + index].ty, context, token, aliases, frame);
        }
        return;
    }
    if spelling(syntax.token) == "Array" && syntax.count == 1 && scalar_array(concrete) {
        infer_type_pattern(syntax.arguments[0], array_element(concrete), context, token, aliases, frame);
        return;
    }
    if spelling(syntax.token) == "Ref" && syntax.count == 1 && array_reference(concrete) {
        infer_type_pattern(syntax.arguments[0], reference_target(concrete), context, token, aliases, frame);
        return;
    }
    let declaration = aggregate_named(syntax.token);
    if declaration >= 0 && aggregate_decls[declaration].kind == Alias {
        let alias = aggregate_decls[declaration];
        if syntax.count != alias.parameter_count { fail(syntax.token, "wrong number of type arguments"); }
        var parent = frame;
        while parent >= 0 {
            if aliases[parent].declaration == declaration { fail(syntax.token, "recursive type alias"); }
            parent = aliases[parent].parent;
        }
        let child = aliases.len;
        aliases.push(InferenceAlias { declaration: declaration, syntax: type_index, parent: frame });
        infer_type_pattern(alias.target, concrete, context, token, aliases, child);
        aliases.pop();
        return;
    }
    if declaration >= 0 && shape_type(concrete) {
        let shape = shapes[concrete - CompositeBase];
        if shape.declaration != declaration || syntax.count != aggregate_decls[declaration].parameter_count {
            fail(token, "type mismatch");
        }
        for index in syntax.count {
            infer_type_pattern(syntax.arguments[index], shape.arguments[index], context, token, aliases, frame);
        }
        return;
    }
    let hint = expected_type(type_index, if frame < 0 { context } else { no_type_bindings() });
    if hint != 0 && hint != concrete { fail(token, "type mismatch"); }
}

fn infer_type(type_index: i64, concrete: i64, context: ResolveContext&, token: i64) {
    var aliases: InferenceAlias[>..<] = [];
    infer_type_pattern(type_index, concrete, context, token, aliases, -1);
}

fn specialize(generic: i64, context: ResolveContext, token: i64) -> i64 {
    for index in context.count {
        if context.types[index] == 0 { fail(token, "cannot infer type argument"); }
    }
    for item in specializations {
        if item.generic == generic && item.context.types == context.types { return item.routine; }
    }
    if specializations.len == 256 { fail(token, "specialization limit of 256 reached"); }
    let id = functions.len;
    var signature = generic_routines[generic].declaration;
    signature.specialization = specializations.len;
    for index in signature.parameter_count {
        signature.parameter_types[index] = resolve_type(signature.parameter_types[index], context);
    }
    signature.result = resolve_type(signature.result, context);
    if is_dynamic(signature.result) && signature.parameter_count == 6 {
        fail(token, "dynamic result requires an ABI destination parameter");
    }
    specializations.push(Specialization { generic: generic, context: context, routine: id });
    functions.push(signature);
    id
}

struct ValueVariant { source: i64, routine: i64, bits: u64 }
var value_variants: ValueVariant[>..<] = [];

fn first_parameter_dispatch(routine: Signature) -> bool {
    let saved = lexer;
    start_lexer(routine.body, routine.body_end);
    let matches = accept("{") && accept("if") && accept(spelling(routine.parameter_names[0])) &&
                  accept("==") && lexer.current.kind == Number && token_text(lexer.next) == "{";
    lexer = saved;
    return matches;
}

fn specialize_call_value(id: i64, input: i64[6]) -> i64 {
    if debug_optimization() { return id; }
    let routine = functions[id];
    if routine.kind != Private || routine.specialization >= 0 || routine.owner >= 0 || routine.recursive_entry ||
       routine.parameter_count < 2 || routine.result != Int || routine.parameter_types[0] != Int ||
       routine.body_end - routine.body > 242 || id == function_id || definition(input[0]).op != Constant { return id; }
    let bits = constant_bits(definition(input[0]));
    var count = 0;
    for variant in value_variants {
        if variant.source != id { continue; }
        if variant.bits == bits { return variant.routine; }
        count++;
    }
    if emit_argument_regions || count == 2 || value_variants.len == 16 { return id; }
    for ty in routine.parameter_types[0..routine.parameter_count] { if ty != Int { return id; } }
    if !first_parameter_dispatch(routine) { return id; }
    var clone = routine;
    clone.value_variant = value_variants.len;
    let target = functions.len;
    value_variants.push(ValueVariant { source: id, routine: target, bits: bits });
    functions.push(clone);
    return target;
}

fn parse_generic_call(generic: i64, hint: i64, explicit: bool, token: i64, receiver: i64 = -1) -> i64 {
    let item = generic_routines[generic];
    var context = ResolveContext { names: item.names, types: [0; 6], count: item.count };
    if explicit {
        expect("::");
        expect("<");
        for index in context.count {
            if index != 0 { expect(","); }
            let mark = type_spellings.len;
            let syntax = type_spelling();
            context.types[index] = resolve_type(syntax, active_types);
            type_spellings.resize(mark);
        }
        if !pending_type_close { accept(","); }
        type_close();
        if pending_type_close { fail(lexer.previous.start, "extra generic closing bracket"); }
        expect("(");
    }
    var args = [0; 6];
    let first = if receiver >= 0 { 1 } else { 0 };
    if receiver >= 0 {
        if item.declaration.parameter_count == 0 { fail(token, "wrong number of arguments"); }
        infer_type(item.declaration.parameter_types[0], values[receiver].ty, context, token);
        args[0] = receiver;
    }
    for index in first..item.declaration.parameter_count {
        if index > first { expect(","); }
        if at(")") { fail(token_offset(), "wrong number of arguments"); }
        let parameter = item.declaration.parameter_types[index];
        let value = typed_expression(1, expected_type(parameter, context), true);
        if value < 0 { fail(token, "argument has no value"); }
        infer_type(parameter, values[value].ty, context, token);
        args[index] = value;
    }
    if item.declaration.parameter_count > first { accept(","); }
    expect(")");
    if hint != 0 && !known_type(item.declaration.result, context) {
        infer_type(item.declaration.result, hint, context, token);
    }
    let routine = specialize(generic, context, token);
    for index in item.declaration.parameter_count {
        require_type(args[index], functions[routine].parameter_types[index], token);
    }
    emit_source_call(routine, args, token)
}
