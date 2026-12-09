let ProductShape = -1;
let ScalarArrayShape = -2;

struct ProductEntry { ty: i64, members: i64[32], count: i64 }
struct ProductKey { members: i64[32], count: i64 }

fn hash(key: ProductKey) -> u64 {
    var result = hash(key.count);
    for index in key.count { result = hash_combine(result, hash(key.members[index])); }
    result
}
struct LetPattern { name: i64, end: i64, arity: i64 }

var products: ProductEntry[>..] = [];
var product_types = dictionary<ProductKey, i64> {};
var scalar_array_types = dictionary<i64, i64> {};
var let_patterns: LetPattern[>..<] = [];

fn product_type(ty: i64) -> bool {
    return shape_type(ty) && shapes[ty - CompositeBase].declaration == ProductShape;
}

fn scalar_array(ty: i64) -> bool {
    return shape_type(ty) && shapes[ty - CompositeBase].declaration == ScalarArrayShape;
}

fn enum_type(ty: i64) -> bool {
    return shape_type(ty) && shapes[ty - CompositeBase].declaration >= 0 &&
           aggregate_decls[shapes[ty - CompositeBase].declaration].kind == Enumeration;
}

fn array_element(ty: i64) -> i64 {
    if ty == Array { return Int; }
    if scalar_array(ty) { return shapes[ty - CompositeBase].arguments[0]; }
    0
}

fn scalar_array_element(ty: i64) -> bool {
    return ty == Int || ty == Signed || ty == Bool || ty == ByteType || ty == Int64 || ty == UInt64;
}

fn construct_reference_type(element: i64, token: i64) -> i64 {
    if array_element(element) > 0 { return ArrayBorrowBase + element; }
    if !scalar_array_element(element) { fail(token, "Ref requires an array or scalar array element type"); }
    return ArrayRefBase + element;
}

fn reference_target(ty: i64) -> i64 {
    return ty - (if borrowed_array(ty) { ArrayBorrowBase } else { ArrayRefBase });
}

fn open_array(value: i64, token: i64) -> i64 {
    let ty = values[value].ty;
    if !borrowed_array(ty) { return value; }
    return call(rt_open_array, reference_target(ty), [value], token);
}

fn receiver_element(ty: i64) -> i64 {
    return array_element(if borrowed_array(ty) { reference_target(ty) } else { ty });
}

fn array_width(element: i64) -> i64 { return if wide_scalar(element) { 2 } else { 1 }; }
fn array_get(element: i64, view: bool = false) -> i64 {
    if view { return if wide_scalar(element) { rt_view_get64 } else { rt_view_get }; }
    return if wide_scalar(element) { rt_get64 } else { rt_get };
}
fn array_set(element: i64, view: bool = false) -> i64 {
    if view { return if wide_scalar(element) { rt_view_set64 } else { rt_view_set }; }
    return if wide_scalar(element) { rt_set64 } else { rt_set };
}
fn array_push(element: i64, view: bool = false) -> i64 {
    if view { return if wide_scalar(element) { rt_view_push64 } else { rt_view_push }; }
    return if wide_scalar(element) { rt_push64 } else { rt_push };
}
fn array_length(element: i64, view: bool = false) -> i64 {
    if view { return if wide_scalar(element) { rt_view_len64 } else { rt_view_len }; }
    return if wide_scalar(element) { rt_array_length64 } else { rt_array_length };
}

fn construct_array_type(element: i64, token: i64) -> i64 {
    if !scalar_array_element(element) && !array_reference(element) {
        fail(token, "array elements require a supported integer, Bool, or Ref type");
    }
    let known = scalar_array_types.get(element);
    if known { return known; }
    let ty = shapes.len + CompositeBase;
    if ty >= ReferenceBase { fail(token, "too many concrete aggregate types"); }
    shapes.push(Shape { declaration: ScalarArrayShape, arguments: [element, 0, 0, 0, 0, 0],
                        first: -1, count: 0, words: 0, array_wrapper: true, complete: true });
    scalar_array_types.insert(element, ty);
    ty
}

fn construct_product_type(members: i64[32], count: i64, token: i64) -> i64 {
    let key = ProductKey { members: members, count: count };
    let known = product_types.get(key);
    if known { return known; }
    let ty = shapes.len + CompositeBase;
    if ty >= ReferenceBase { fail(token, "too many concrete aggregate types"); }
    let first = shape_forms.len;
    shape_forms.push(ShapeForm { name: -1, kind: TupleVariant, first: shape_fields.len, count: count });
    var offset = 0;
    for index in count {
        let member = members[index];
        let eff = repr_type(member);
        if vector_type(eff) { fail(token, "product fields cannot store SIMD vectors"); }
        if eff == Array || (shape_type(eff) && shapes[eff - CompositeBase].array_wrapper) {
            fail(token, "product members require a fixed inline layout");
        }
        let indirect = incomplete_shape(member);
        shape_fields.push(ShapeField { name: -1, ty: member, offset: offset,
                                       writable: false, indirect: indirect });
        offset += if indirect { 1 } else { shape_words(member) };
    }
    if offset > 256 { fail(token, "inline product exceeds 256 scalar words"); }
    shapes.push(Shape { declaration: ProductShape, arguments: [0; 6], first: first,
                        count: 1, words: offset, array_wrapper: false, complete: true });
    products.push(ProductEntry { ty: ty, members: members, count: count });
    product_types.insert(key, ty);
    ty
}

fn contains_product_separator() -> bool {
    // A group forwards its entire expected type. A product uses one
    // member type per element. Inspect only the parenthesis interior.
    let resume = lexer.position;
    lexer.position = lexer.current.start;
    var nested = 0;
    var angles = 0;
    var qualified = false;
    var product = false;
    while true {
        let token = next_token();
        if token.kind == End { break; }
        let word = token_text(token);
        if word == "(" || word == "[" || word == "{" { nested++; }
        else if word == ")" || word == "]" || word == "}" {
            if nested == 0 { break; }
            nested--;
        } else if nested == 0 {
            if word == "<" && (qualified || angles > 0) { angles++; }
            else if word == ">" && angles > 0 { angles--; }
            else if word == ">>" && angles > 0 { angles = max(0, angles - 2); }
            else if word == "," && angles == 0 { product = true; break; }
        }
        qualified = word == "::";
    }
    lexer.position = resume;
    return product;
}

fn product_expression(hint: i64, token: i64) -> i64 {
    if accept(")") { return unit_value(token); }
    var form_index = -1;
    if product_type(hint) && contains_product_separator() { form_index = shapes[hint - CompositeBase].first; }
    let expected = if form_index >= 0 { shape_fields[shape_forms[form_index].first].ty } else { hint };
    var items = [0; 32];
    var members = [0; 32];
    items[0] = typed_expression(1, expected, true);
    if accept(")") { return items[0]; }
    if items[0] < 0 { fail(token, "product initializer has no value"); }
    expect(",");
    var count = 1;
    members[0] = values[items[0]].ty;
    while !accept(")") {
        if count == 32 { fail(token_offset(), "at most 32 product fields"); }
        let next_type = if form_index >= 0 && count < shape_forms[form_index].count {
            shape_fields[shape_forms[form_index].first + count].ty
        } else { 0 };
        items[count] = typed_expression(1, next_type, true);
        if items[count] < 0 { fail(token, "product initializer has no value"); }
        members[count] = values[items[count]].ty;
        count++;
        if !accept(",") { expect(")"); break; }
    }
    if count < 2 { fail(token, "product requires at least two fields"); }
    let ty = construct_product_type(members, count, token);
    let owner = alloc_value(ty, token);
    let form = shape_forms[shapes[ty - CompositeBase].first];
    for index in count { store_member(owner, shape_fields[form.first + index], items[index], token); }
    owner
}

fn array_expression(hint: i64, token: i64) -> i64 {
    var ty = if array_element(hint) > 0 { hint } else { 0 };
    var owner = if ty != 0 { alloc_value(ty, token) } else { -1 };
    while !accept("]") {
        let item = typed_expression(1, array_element(ty), true);
        if item < 0 { fail(token, "array initializer has no value"); }
        if ty == 0 {
            ty = construct_array_type(values[item].ty, token);
            owner = alloc_value(ty, token);
        }
        require_type(item, array_element(ty), token);
        call(array_push(array_element(ty)), 0, [owner, item], token);
        if !accept(",") { expect("]"); break; }
    }
    if owner < 0 { fail(token, "empty array requires an expected element type"); }
    owner
}

fn borrow_array_element(owner: i64, index: i64, element: i64, token: i64) -> i64 {
    if !scalar_array_element(element) { fail(token, "array element borrow requires a scalar element type"); }
    let ty = construct_reference_type(element, token);
    return call(rt_array_ref, ty, [open_array(owner, token), index, constant(array_width(element), token)], token);
}

fn array_index() -> i64 {
    let token = token_offset();
    let index = typed_expression(1, Int, true);
    if index < 0 || (values[index].ty != Int && values[index].ty != Signed) {
        fail(token, "array index must be an integer");
    }
    index
}

let MaxLetTupleDepth = 128;

fn read_let_tuple() -> i64 {
    return read_let_tuple_depth(0);
}

recursive fn read_let_tuple_depth(depth: i64) -> i64 {
    let token = token_offset();
    if depth >= MaxLetTupleDepth { fail(token, "product binding is nested too deeply"); }
    let id = let_patterns.len;
    let_patterns.push(LetPattern { name: token, end: id + 1, arity: 0 });
    if !accept("(") {
        name();
        return id;
    }
    var count = 0;
    while !accept(")") {
        read_let_tuple_depth(depth + 1);
        count++;
        if !accept(",") { expect(")"); break; }
    }
    if count < 2 || count > 32 { fail(token, "product binding requires 2 through 32 fields"); }
    let_patterns[id].arity = count;
    let_patterns[id].end = let_patterns.len;
    id
}

fn bind_let_tuple(id: i64, value: i64, scope: i64) {
    bind_let_tuple_depth(id, value, scope, 0);
}

recursive fn bind_let_tuple_depth(id: i64, value: i64, scope: i64, depth: i64) {
    let item = let_patterns[id];
    if depth >= MaxLetTupleDepth { fail(item.name, "product binding is nested too deeply"); }
    if item.arity == 0 { bind_pattern(item.name, value, scope); return; }
    let ty = values[value].ty;
    if !product_type(ty) { fail(item.name, "product binding requires a product value"); }
    let form = shape_forms[shapes[ty - CompositeBase].first];
    if form.count != item.arity { fail(item.name, "product binding has the wrong arity"); }
    var child = id + 1;
    for index in form.count {
        let field = shape_fields[form.first + index];
        bind_let_tuple_depth(child, load_member(value, field, item.name), scope, depth + 1);
        child = let_patterns[child].end;
    }
}
