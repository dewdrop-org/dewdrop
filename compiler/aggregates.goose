let Structure = 1;
let Enumeration = 2;
let Alias = 3;
let UnitVariant = 1;
let TupleVariant = 2;
let NamedVariant = 3;

struct TypeSpelling { token: i64, count: i64, arguments: i64[32] }
struct AggregateDecl {
    name: i64, kind: i64, parameters: i64[6], parameter_count: i64,
    first: i64, count: i64, target: i64
}
struct FormDecl { name: i64, kind: i64, first: i64, count: i64 }
struct MemberDecl { name: i64, syntax: i64, writable: bool }
struct Shape {
    declaration: i64, arguments: i64[6], first: i64, count: i64,
    words: i64, array_wrapper: bool, complete: bool, arena: bool = false,
    newtype_repr: i64 = 0
}
struct ShapeForm { name: i64, kind: i64, first: i64, count: i64 }
struct ShapeField { name: i64, ty: i64, offset: i64, writable: bool, indirect: bool = false }
struct AggregateKey { declaration: i64, arguments: i64[6] }

fn hash(key: AggregateKey) -> u64 {
    var result = hash(key.declaration);
    for argument in key.arguments { result = hash_combine(result, hash(argument)); }
    result
}
struct ResolveContext { names: i64[6], types: i64[6], count: i64, owner: i64 = 0 }

var type_spellings: TypeSpelling[>..<] = [];
var aggregate_decls: AggregateDecl[>..] = [];
var form_decls: FormDecl[>..] = [];
var member_decls: MemberDecl[>..] = [];
var shapes: Shape[>..] = [];
var aggregate_shapes = dictionary<AggregateKey, i64> {};
var active_aggregate_shapes: i64[>..<] = [];
var shape_forms: ShapeForm[>..] = [];
var shape_fields: ShapeField[>..] = [];
var pending_type_close = false;
var type_nesting = 0;
var alias_types = dictionary<AggregateKey, i64> {};
var active_aliases = dictionary<i64, bool> {};

fn aggregate_named(token: i64) -> i64 {
    return declaration_index(token, AggregateDeclaration);
}

recursive fn type_spelling() -> i64 {
    let token = token_offset();
    if type_nesting == 128 { fail(token, "type is nested too deeply"); }
    type_nesting++;
    defer type_nesting--;
    var args = [0; 32];
    var count = 0;
    if accept("[") {
        args[0] = type_spelling();
        expect(";");
        args[1] = number();
        count = 1;
        expect("]");
    } else if accept("(") {
        if !accept(")") {
            args[0] = type_spelling();
            if accept(")") { return args[0]; }
            expect(",");
            count = 1;
            while !accept(")") {
                if count == 32 { fail(token_offset(), "at most 32 product fields"); }
                args[count] = type_spelling();
                count++;
                if !accept(",") { expect(")"); break; }
            }
            if count < 2 { fail(token, "product requires at least two fields"); }
        }
    } else {
        name();
        if accept("<") {
            while true {
                if count == 6 { fail(token_offset(), "at most six type arguments"); }
                args[count] = type_spelling();
                count++;
                if pending_type_close || !accept(",") || at(">") || at(">>") { break; }
            }
            type_close();
        }
    }
    let id = type_spellings.len;
    type_spellings.push(TypeSpelling { token: token, count: count, arguments: args });
    id
}

fn type_close() {
    if pending_type_close { pending_type_close = false; }
    else if accept(">>") { pending_type_close = true; }
    else { expect(">"); }
}

fn read_type() -> i64 {
    let type_index = type_spelling();
    if pending_type_close { fail(lexer.previous.start, "extra generic closing bracket"); }
    type_index
}

fn read_named_fields(allow_mutation: bool) {
    expect("{");
    let start = member_decls.len;
    while !accept("}") {
        let selected = lexer.current.kind != Feature || feature_conditions_match();
        if allow_mutation && at("private") && !following(":") { expect("private"); }
        let writable = allow_mutation && at("mut") && !following(":") && accept("mut");
        let token = name();
        expect(":");
        if !selected { skip_feature_extent(false, true); continue; }
        for index in start..member_decls.len {
            if spelling(member_decls[index].name) == spelling(token) { fail(token, "duplicate field"); }
        }
        let syntax = read_type();
        if member_decls.len - start == 256 { fail(token, "at most 256 aggregate fields"); }
        member_decls.push(MemberDecl { name: token, syntax: syntax, writable: writable });
        item_end();
    }
}

fn read_aggregate(kind: i64) {
    let token = name();
    check_top_name(token);
    let type_parameters = type_parameter_list();
    if freestanding && kind == Alias && type_parameters.count != 0 { fail(token, "freestanding type aliases cannot be generic"); }
    let first = form_decls.len;
    var target = -1;
    if kind == Alias {
        expect("=");
        target = read_type();
        item_end();
    } else if kind == Structure {
        let fields_start = member_decls.len;
        read_named_fields(true);
        form_decls.push(FormDecl { name: token, kind: NamedVariant, first: fields_start,
                                   count: member_decls.len - fields_start });
    } else {
        expect("{");
        while !accept("}") {
            let variant = name();
            if form_decls.len - first == 256 { fail(variant, "at most 256 enum variants"); }
            for index in first..form_decls.len {
                if spelling(form_decls[index].name) == spelling(variant) { fail(variant, "duplicate variant"); }
            }
            let fields_start = member_decls.len;
            var form = UnitVariant;
            if at("{") {
                form = NamedVariant;
                read_named_fields(false);
            } else if accept("(") {
                form = TupleVariant;
                while true {
                    let syntax = read_type();
                    if member_decls.len - fields_start == 256 { fail(variant, "at most 256 payload fields"); }
                    member_decls.push(MemberDecl { name: -1, syntax: syntax, writable: false });
                    if !accept(",") || at(")") { break; }
                }
                expect(")");
            }
            form_decls.push(FormDecl { name: variant, kind: form, first: fields_start,
                                       count: member_decls.len - fields_start });
            item_end();
        }
    }
    if freestanding && kind != Alias && !(kind == Enumeration && form_decls.len - first == 1 &&
       form_decls[first].kind == TupleVariant && form_decls[first].count == 1) {
        fail(token, "freestanding declarations must use scalar storage");
    }
    declare_name(token, AggregateDeclaration, aggregate_decls.len);
    aggregate_decls.push(AggregateDecl { name: token, kind: kind, parameters: type_parameters.names,
                                        parameter_count: type_parameters.count, first: first,
                                        count: form_decls.len - first, target: target });
}

fn is_single_value_enum_decl(decl: AggregateDecl) -> bool {
    return decl.kind == Enumeration && decl.count == 1 &&
           form_decls[decl.first].kind == TupleVariant && form_decls[decl.first].count == 1;
}

fn shape_type(ty: i64) -> bool {
    return ty >= CompositeBase && ty < ReferenceBase;
}

fn is_newtype(ty: i64) -> bool {
    return shape_type(ty) && (ty - CompositeBase) < shapes.len && shapes[ty - CompositeBase].newtype_repr != 0;
}

fn repr_type(ty: i64) -> i64 {
    return if shape_type(ty) && (ty - CompositeBase) < shapes.len && shapes[ty - CompositeBase].newtype_repr != 0 {
        shapes[ty - CompositeBase].newtype_repr
    } else { ty };
}

fn shape_words(ty: i64) -> i64 {
    let eff = repr_type(ty);
    return if shape_type(eff) { shapes[eff - CompositeBase].words } else if two_word(eff) { 2 } else { 1 };
}

fn no_type_bindings() -> ResolveContext {
    return ResolveContext { names: [0, 0, 0, 0, 0, 0], types: [0, 0, 0, 0, 0, 0], count: 0 };
}

recursive fn resolve_type(type_index: i64, environment: ResolveContext) -> i64 {
    let syntax = type_spellings[type_index];
    let token = syntax.token;
    let word = spelling(token);
    if word == "[" {
        let elem = resolve_type(syntax.arguments[0], environment);
        let len = syntax.arguments[1];
        if elem == ByteType { return ByteArrayBase + len; }
        if !(integer_type(elem) || float_type(elem) || elem == Bool || elem == StringType) {
            fail(token, "fixed array element must be a scalar or String");
        }
        if len > 16777215 { fail(token, "fixed array length exceeds limit"); }
        return fixed_array_type(elem, len);
    }
    if word == "(" {
        if syntax.count == 0 { return Unit; }
        var members = [0; 32];
        for index in syntax.count { members[index] = resolve_type(syntax.arguments[index], environment); }
        return construct_product_type(members, syntax.count, token);
    }
    if word == "Self" && environment.owner > 0 {
        if syntax.count != 0 { fail(token, "Self does not take type arguments"); }
        return environment.owner;
    }
    if word == "Array" && syntax.count == 1 {
        return construct_array_type(resolve_type(syntax.arguments[0], environment), token);
    }
    if word == "Ref" && syntax.count == 1 {
        return construct_reference_type(resolve_type(syntax.arguments[0], environment), token);
    }
    for index in environment.count {
        if spelling(environment.names[index]) != word { continue; }
        if syntax.count != 0 { fail(token, "type parameter cannot take arguments"); }
        return environment.types[index];
    }
    let scalar = scalar_type(word);
    if scalar != 0 {
        if syntax.count != 0 { fail(token, "type does not take arguments in this profile"); }
        return scalar;
    }
    if word == "ref" { fail(token, "owner reference cannot cross a function boundary"); }
    let declaration = aggregate_named(token);
    if declaration < 0 { fail(token, "unknown type"); }
    if aggregate_decls[declaration].parameter_count != syntax.count { fail(token, "wrong number of type arguments"); }
    var args = [0, 0, 0, 0, 0, 0];
    for index in syntax.count { args[index] = resolve_type(syntax.arguments[index], environment); }
    resolve_aggregate(declaration, args, token)
}

recursive fn resolve_aggregate(id: i64, args: i64[6], token: i64) -> i64 {
    let declaration = aggregate_decls[id];
    let environment = ResolveContext { names: declaration.parameters, types: args,
                                       count: declaration.parameter_count };
    if declaration.kind == Alias {
        let key = AggregateKey { declaration: id, arguments: args };
        let known = alias_types.get(key);
        if known { return known; }
        if active_aliases.contains(id) { fail(token, "recursive type alias"); }
        active_aliases.insert(id, true);
        let result = resolve_type(declaration.target, environment);
        active_aliases.remove(id);
        alias_types.insert(key, result);
        return result;
    }
    let key = AggregateKey { declaration: id, arguments: args };
    let known = aggregate_shapes.get(key);
    if known {
        if !shapes[known].complete { shapes[known].arena = true; }
        return known + CompositeBase;
    }
    for active in active_aggregate_shapes {
        if shapes[active].declaration == id { fail(token, "recursive type expands its generic arguments"); }
    }
    if shapes.len + CompositeBase >= ReferenceBase { fail(token, "too many concrete aggregate types"); }
    let slot = shapes.len;
    let first = shape_forms.len;
    shapes.push(Shape { declaration: id, arguments: args, first: first, count: declaration.count,
                        words: 0, array_wrapper: false, complete: false });
    aggregate_shapes.insert(key, slot);
    active_aggregate_shapes.push(slot);
    for index in declaration.count {
        let form = form_decls[declaration.first + index];
        let start = shape_fields.len;
        shape_forms.push(ShapeForm { name: form.name, kind: form.kind, first: start, count: form.count });
        for field in form.count {
            let member = member_decls[form.first + field];
            shape_fields.push(ShapeField { name: member.name, ty: 0, offset: 0, writable: member.writable });
        }
    }
    if is_single_value_enum_decl(declaration) {
        let form = form_decls[declaration.first];
        let concrete = shape_forms[first];
        let member = member_decls[form.first];
        let inner = resolve_type(member.syntax, environment);
        if incomplete_shape(inner) { fail(token, "recursive single-value enum has infinite size"); }
        let eff = repr_type(inner);
        if freestanding && !raw_scalar(eff) { fail(token, "freestanding declarations must use scalar storage"); }
        shape_fields[concrete.first].ty = inner;
        shape_fields[concrete.first].offset = 0;
        shape_fields[concrete.first].indirect = false;
        shapes[slot].newtype_repr = eff;
        shapes[slot].words = if is_dynamic(eff) && shape_type(eff) { shapes[eff - CompositeBase].words }
                             else if two_word(eff) { 2 } else { 1 };
        shapes[slot].array_wrapper = eff == Array || (shape_type(eff) && shapes[eff - CompositeBase].array_wrapper);
        shapes[slot].arena = shape_type(eff) && shapes[eff - CompositeBase].arena;
        shapes[slot].complete = true;
        invariant(active_aggregate_shapes[active_aggregate_shapes.len - 1] == slot);
        active_aggregate_shapes.pop();
        return slot + CompositeBase;
    }
    let tag_words = if declaration.kind == Enumeration { 1 } else { 0 };
    var size = tag_words;
    for index in declaration.count {
        let form = form_decls[declaration.first + index];
        let concrete = shape_forms[first + index];
        var offset = tag_words;
        for field in form.count {
            let member = member_decls[form.first + field];
            let ty = resolve_type(member.syntax, environment);
            let eff = repr_type(ty);
            if vector_type(eff) { fail(member.name, "aggregate fields cannot store SIMD vectors"); }
            if array_element(eff) > 0 && declaration.kind == Structure && form.count == 1 && !member.writable {
                shapes[slot].array_wrapper = true;
            } else if eff == Array || (shape_type(eff) && shapes[eff - CompositeBase].array_wrapper) {
                fail(token, "growable array must be the only member of its struct");
            }
            let indirect = incomplete_shape(ty);
            shape_fields[concrete.first + field].ty = ty;
            shape_fields[concrete.first + field].offset = offset;
            shape_fields[concrete.first + field].indirect = indirect;
            offset += if indirect { 1 } else { shape_words(ty) };
        }
        if offset > size { size = offset; }
    }
    if size > 256 { fail(token, "inline aggregate exceeds 256 scalar words"); }
    shapes[slot].words = size;
    shapes[slot].complete = true;
    invariant(active_aggregate_shapes[active_aggregate_shapes.len - 1] == slot);
    active_aggregate_shapes.pop();
    slot + CompositeBase
}

fn parse_type() -> i64 {
    let mark = type_spellings.len;
    let ty = resolve_type(read_type(), active_types);
    type_spellings.resize(mark);
    return ty;
}

fn aggregate_for_constructor(declaration: i64, hint: i64, token: i64) -> i64 {
    if shape_type(hint) && shapes[hint - CompositeBase].declaration == declaration { return hint; }
    if aggregate_decls[declaration].parameter_count != 0 {
        fail(token, "generic constructor requires a concrete expected type");
    }
    resolve_aggregate(declaration, [0, 0, 0, 0, 0, 0], token)
}

fn shape_named_form(ty: i64, token: i64) -> i64 {
    let shape = shapes[ty - CompositeBase];
    for index in shape.count {
        if spelling(shape_forms[shape.first + index].name) == spelling(token) { return index; }
    }
    fail(token, "unknown enum variant");
    -1
}

fn shape_named_field(form: ShapeForm, token: i64) -> i64 {
    for index in form.first..(form.first + form.count) {
        if spelling(shape_fields[index].name) == spelling(token) { return index; }
    }
    fail(token, "unknown struct field");
    -1
}

fn alloc_value(ty: i64, token: i64) -> i64 {
    let eff = repr_type(ty);
    if !shape_type(eff) || shapes[eff - CompositeBase].array_wrapper {
        return call(rt_array, ty, [], token);
    }
    let arena = if shapes[eff - CompositeBase].arena { 1 } else { 0 };
    return append_instruction(ObjectAlloc, ty, [], shape_words(eff), arena, token);
}

fn load_slot(owner: i64, offset: i64, ty: i64, token: i64) -> i64 {
    return append_instruction(SlotLoad, ty, [owner], offset, 0, token);
}

fn store_slot(owner: i64, offset: i64, value: i64, token: i64) {
    append_instruction(SlotStore, 0, [owner, value], offset, 0, token);
}

fn snapshot_member(owner: i64, offset: i64, ty: i64, arena: bool, token: i64) -> i64 {
    let words = shape_words(ty);
    let dest = append_instruction(ObjectAlloc, ty, [], words, if arena { 1 } else { 0 }, token);
    call(rt_region, 0, [dest, constant(0, token), owner, constant(offset, token), constant(words, token)], token);
    return dest;
}

fn store_member(owner: i64, field: ShapeField, value: i64, token: i64) {
    require_type(value, field.ty, token);
    let eff = repr_type(field.ty);
    let stored = if eff != field.ty { append_instruction(Rebrand, eff, [value], 0, 0, token) } else { value };
    if field.indirect {
        // A published box is a snapshot. Copies of its enclosing aggregate
        // may share the handle until a chained write replaces that box.
        let box = snapshot_member(stored, 0, eff, true, token);
        store_slot(owner, field.offset, box, token);
    } else if shape_type(eff) {
        let offset = constant(field.offset, token);
        let zero = constant(0, token);
        let width = constant(shape_words(eff), token);
        call(rt_region, 0, [owner, offset, stored, zero, width], token);
    } else if two_word(eff) || eff == Float32 {
        let low = append_instruction(ExtractLow32, Int, [stored], 0, 0, token);
        store_slot(owner, field.offset, low, token);
        if two_word(eff) {
            let high = append_instruction(ExtractHigh32, Int, [stored], 0, 0, token);
            store_slot(owner, field.offset + 1, high, token);
        }
    } else { store_slot(owner, field.offset, stored, token); }
}

fn load_member(owner: i64, field: ShapeField, token: i64) -> i64 {
    let eff = repr_type(field.ty);
    var loaded = -1;
    if two_word(eff) {
        let low = load_slot(owner, field.offset, Int, token);
        let high = load_slot(owner, field.offset + 1, Int, token);
        loaded = append_instruction(Join64, eff, [low, high], 0, 0, token);
    } else if eff == Float32 {
        let bits = load_slot(owner, field.offset, Int, token);
        loaded = append_instruction(Float32FromBits, Float32, [bits], 0, 0, token);
    } else if !shape_type(eff) {
        loaded = load_slot(owner, field.offset, eff, token);
    } else if field.indirect {
        let box = load_slot(owner, field.offset, eff, token);
        loaded = snapshot_member(box, 0, eff, false, token);
    } else {
        loaded = snapshot_member(owner, field.offset, eff, false, token);
    }
    if eff != field.ty { return append_instruction(Rebrand, field.ty, [loaded], 0, 0, token); }
    return loaded;
}

fn follow_boxed_members(owner: i64, path: const ShapeField[:], write: bool, token: i64) -> i64 {
    var base = owner;
    for field in path {
        let box = load_slot(base, field.offset, field.ty, token);
        if write {
            let copy = snapshot_member(box, 0, field.ty, true, token);
            store_slot(base, field.offset, copy, token);
            base = copy;
        } else { base = box; }
    }
    return base;
}

var boxed_member_path: ShapeField[>..<] = [];

fn field_access(owner: i64, soft: bool, write_field: bool, hint: i64 = 0) -> i64 {
    var ty = values[owner].ty;
    boxed_member_path.resize(0);
    var offset = 0;
    while true {
        expect(".");
        let token = name();
        if (soft || !new_line()) && (at("(") || at("::")) {
            if boxed_member_path.len == 0 && ty == values[owner].ty && offset == 0 {
                return receiver_call(owner, token, hint);
            }
            let base = follow_boxed_members(owner, boxed_member_path, false, token);
            let member = ShapeField { name: token, ty: ty, offset: offset, writable: false };
            return receiver_call(load_member(base, member, token), token, hint);
        }
        if !shape_type(ty) { fail(token, "field access requires a struct"); }
        let shape = shapes[ty - CompositeBase];
        if shape.declaration < 0 || aggregate_decls[shape.declaration].kind != Structure {
            fail(token, "match the enum before accessing its payload");
        }
        var field = shape_fields[shape_named_field(shape_forms[shape.first], token)];
        field.offset += offset;
        if at(".") {
            if shape.array_wrapper {
                return append_instruction(Rebrand, field.ty, [owner], 0, 0, token);
            }
            if byte_sequence(field.ty) || receiver_element(field.ty) > 0 || fixed_array(field.ty) {
                return load_member(follow_boxed_members(owner, boxed_member_path, false, token), field, token);
            }
            if field.indirect {
                boxed_member_path.push(field);
                offset = 0;
            } else { offset = field.offset; }
            ty = field.ty;
            continue;
        }
        if !new_line() && at("=") {
            if !write_field { fail(token, "a field assignment must be a block item"); }
            if !field.writable { fail(token, "cannot assign to an immutable field"); }
            let base = follow_boxed_members(owner, boxed_member_path, true, token);
            expect("=");
            let replacement = typed_expression(1, field.ty, false);
            store_member(base, field, replacement, token);
            return unit_value(token);
        }
        if shape.array_wrapper { return append_instruction(Rebrand, field.ty, [owner], 0, 0, token); }
        return load_member(follow_boxed_members(owner, boxed_member_path, false, token), field, token);
    }
    -1
}

fn initialize_member(owner: i64, field: ShapeField, value: i64, token: i64) {
    if shapes[values[owner].ty - CompositeBase].array_wrapper {
        require_type(value, field.ty, token);
        call(rt_replace, 0, [owner, value], token);
    } else { store_member(owner, field, value, token); }
}

fn named_constructor(owner: i64, form: ShapeForm, token: i64) {
    expect("{");
    var inputs = [-1; 256];
    var count = 0;
    while !accept("}") {
        let member = name();
        let slot = shape_named_field(form, member);
        let index = slot - form.first;
        if inputs[index] >= 0 { fail(member, "duplicate constructor field"); }
        let field = shape_fields[slot];
        expect(":");
        let value = typed_expression(1, field.ty, false);
        require_type(value, field.ty, member);
        inputs[index] = value;
        count++;
        item_end();
    }
    if count != form.count { fail(token, "constructor is missing a field"); }
    for index in form.count {
        initialize_member(owner, shape_fields[form.first + index], inputs[index], token);
    }
}

fn construct(ty: i64, tag: i64, token: i64) -> i64 {
    let shape = shapes[ty - CompositeBase];
    let form = shape_forms[shape.first + tag];
    if shape.newtype_repr != 0 {
        let field = shape_fields[form.first];
        var input = -1;
        if form.kind == NamedVariant {
            expect("::");
            expect("{");
            let member = name();
            if spelling(member) != spelling(field.name) { fail(member, "unknown struct field"); }
            expect(":");
            input = typed_expression(1, field.ty, false);
            require_type(input, field.ty, token);
            item_end();
            expect("}");
        } else {
            expect("(");
            input = typed_expression(1, field.ty, true);
            require_type(input, field.ty, token);
            accept(",");
            expect(")");
        }
        return append_instruction(Rebrand, ty, [input], 0, 0, token);
    }
    let owner = alloc_value(ty, token);
    if aggregate_decls[shape.declaration].kind == Enumeration {
        let tag_value = constant(tag, token);
        store_slot(owner, 0, tag_value, token);
    }
    if form.kind == NamedVariant {
        expect("::");
        named_constructor(owner, form, token);
    } else if form.kind == TupleVariant {
        expect("(");
        var inputs = [-1; 256];
        for index in form.count {
            if index != 0 { expect(","); }
            let field = shape_fields[form.first + index];
            inputs[index] = typed_expression(1, field.ty, true);
            require_type(inputs[index], field.ty, token);
        }
        accept(",");
        expect(")");
        for index in form.count {
            store_member(owner, shape_fields[form.first + index], inputs[index], token);
        }
    }
    owner
}

fn qualified_value(token: i64, hint: i64) -> i64 {
    let declaration = aggregate_named(token);
    if declaration < 0 && following("{") && enum_type(hint) {
        return construct(hint, shape_named_form(hint, token), token);
    }
    if declaration < 0 || aggregate_decls[declaration].kind == Alias ||
       (aggregate_decls[declaration].kind == Structure && !following("{")) {
        let owner = qualified_owner(token, hint);
        expect("::");
        return qualified_method(owner, name());
    }
    let item = aggregate_decls[declaration];
    var variant = 0;
    if item.kind == Enumeration {
        expect("::");
        let member = name();
        let owner = qualified_owner(token, hint);
        if owner != 0 && method_named(owner, member) >= 0 { return qualified_method(owner, member); }
        variant = declared_form(item, member);
    }
    if item.parameter_count != 0 &&
       (!shape_type(hint) || shapes[hint - CompositeBase].declaration != declaration) {
        return inferred_constructor(declaration, variant, token);
    }
    let ty = aggregate_for_constructor(declaration, hint, token);
    construct(ty, variant, token)
}

fn inferred_constructor(declaration: i64, variant: i64, token: i64) -> i64 {
    let item = aggregate_decls[declaration];
    let form = form_decls[item.first + variant];
    var context = ResolveContext { names: item.parameters, types: [0; 6], count: item.parameter_count };
    var inputs: i64[256] = [-1; 256];
    if form.kind == NamedVariant {
        expect("::");
        expect("{");
        while !accept("}") {
            let field = name();
            var slot = -1;
            for index in form.count {
                if spelling(member_decls[form.first + index].name) == spelling(field) { slot = index; break; }
            }
            if slot < 0 { fail(field, "unknown struct field"); }
            if inputs[slot] >= 0 { fail(field, "duplicate constructor field"); }
            expect(":");
            let term = member_decls[form.first + slot].syntax;
            let value = typed_expression(1, expected_type(term, context), false);
            if value < 0 { fail(field, "field initializer has no value"); }
            infer_type(term, values[value].ty, context, field);
            inputs[slot] = value;
            item_end();
        }
    } else if form.kind == TupleVariant {
        expect("(");
        for index in form.count {
            if index > 0 { expect(","); }
            let term = member_decls[form.first + index].syntax;
            let value = typed_expression(1, expected_type(term, context), true);
            if value < 0 { fail(token, "payload initializer has no value"); }
            infer_type(term, values[value].ty, context, token);
            inputs[index] = value;
        }
        accept(",");
        expect(")");
    }
    for index in form.count {
        if inputs[index] < 0 { fail(token, "constructor is missing a field"); }
    }
    for index in context.count {
        if context.types[index] == 0 { fail(token, "generic constructor requires a concrete expected type"); }
    }
    let ty = resolve_aggregate(declaration, context.types, token);
    if shapes[ty - CompositeBase].newtype_repr != 0 {
        return append_instruction(Rebrand, ty, [inputs[0]], 0, 0, token);
    }
    let owner = alloc_value(ty, token);
    if item.kind == Enumeration {
        let tag = constant(variant, token);
        let zero = constant(0, token);
        call(rt_set, 0, [owner, zero, tag], token);
    }
    let layout = shape_forms[shapes[ty - CompositeBase].first + variant];
    for index in form.count {
        let field = shape_fields[layout.first + index];
        initialize_member(owner, field, inputs[index], token);
    }
    owner
}

fn declared_form(declaration: AggregateDecl, token: i64) -> i64 {
    for index in declaration.count {
        if spelling(form_decls[declaration.first + index].name) == spelling(token) { return index; }
    }
    fail(token, "unknown enum variant");
    -1
}

fn incomplete_shape(ty: i64) -> bool {
    return shape_type(ty) && !shapes[ty - CompositeBase].complete;
}

fn uses_recursive_arena() -> bool {
    for shape in shapes {
        if shape.arena { return true; }
    }
    false
}
