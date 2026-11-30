// Follow calls in the lowering view, including implicit runtime calls.
// Only reachable source bodies need the second optimization scan.
var retained_routines: bool[>..] = [];
var routines_to_plan: i64[>..] = [];

fn retain_routine(id: i64) {
    if retained_routines[id] { return; }
    retained_routines[id] = true;
    if functions[id].kind >= Private { routines_to_plan.push(id); }
}

fn start_reachability() {
    retained_routines.resize(functions.len, false);
    for routine, id in functions {
        // The only address-taken entry, bridge_entry, must also be exported.
        if exposed(routine) { retain_routine(id); }
    }
}

fn lowering_callee(node: InstructionNode) -> i64 {
    return match node.op {
        Call => if functions[node.a].raw_op == 0 || functions[node.a].raw_op == RawSymbolAddress { node.a } else { -1 },
        ObjectAlloc => rt_object,
        SlotLoad => rt_get,
        SlotStore => rt_set,
        RootCheck => rt_check,
        RecordAddress => if native_target { rt_field_address } else { -1 },
        CheckNonZero, CheckDivisionOverflow, CheckNull, CheckBounds, CheckTrue, FailGuard => rt_numeric_trap,
        _ => -1
    };
}

fn follow_routine_references() {
    for block_id in lowered_blocks {
        let item = blocks[block_id];
        for index in item.first..item.end {
            let callee = lowering_callee(emitted_node(index));
            if callee >= 0 { retain_routine(callee); }
        }
    }
}
