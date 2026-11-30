// A B-tree with up to three flags per node. Store names and values once in
// an append-only byte array. Both arrays stay empty until a flag is supplied.
struct FeatureBinding { first: i64 = 0, separator: i64 = 0, end: i64 = 0 }
struct FeatureNode {
    count: i64 = 0,
    keys: FeatureBinding[3] = [FeatureBinding {}; 3],
    children: i64[4] = [-1; 4]
}

var feature_text: u8[>..] = [];
var feature_nodes: FeatureNode[>..] = [];
var feature_root = -1;

fn feature_order(left: const u8[:], right: const u8[:]) -> i64 {
    for index in min(left.len, right.len) {
        if left[index] != right[index] { return (left[index] as i64) - right[index]; }
    }
    return left.len - right.len;
}

fn feature_key(binding: FeatureBinding) -> const u8[:] {
    return feature_text[binding.first..binding.separator];
}

fn feature_value(binding: FeatureBinding) -> const u8[:] {
    return feature_text[(binding.separator + 1)..binding.end];
}

fn feature_slot(node: i64, key: const u8[:]) -> i64 {
    var slot = 0;
    while slot < feature_nodes[node].count && feature_order(key, feature_key(feature_nodes[node].keys[slot])) > 0 {
        slot++;
    }
    return slot;
}

fn find_feature(key: const u8[:]) -> i64, i64 {
    var node = feature_root;
    while node >= 0 {
        let slot = feature_slot(node, key);
        if slot < feature_nodes[node].count && key == feature_key(feature_nodes[node].keys[slot]) {
            return node, slot;
        }
        node = feature_nodes[node].children[slot];
    }
    return -1, 0;
}

fn create_feature_node() -> i64 {
    let node = feature_nodes.len;
    feature_nodes.push(FeatureNode {});
    return node;
}

fn split_feature_child(parent: i64, slot: i64) {
    let left = feature_nodes[parent].children[slot];
    let right = create_feature_node();
    let middle = feature_nodes[left].keys[1];
    feature_nodes[right].keys[0] = feature_nodes[left].keys[2];
    feature_nodes[right].children[0] = feature_nodes[left].children[2];
    feature_nodes[right].children[1] = feature_nodes[left].children[3];
    feature_nodes[right].count = 1;
    feature_nodes[left].count = 1;

    var index = feature_nodes[parent].count;
    while index > slot {
        feature_nodes[parent].keys[index] = feature_nodes[parent].keys[index - 1];
        feature_nodes[parent].children[index + 1] = feature_nodes[parent].children[index];
        index--;
    }
    feature_nodes[parent].keys[slot] = middle;
    feature_nodes[parent].children[slot + 1] = right;
    feature_nodes[parent].count++;
}

fn insert_feature(definition: const u8[:], separator: i64) {
    let key = definition[..separator];
    let first = feature_text.len;
    feature_text.append(definition);
    let binding = FeatureBinding { first: first, separator: first + separator, end: feature_text.len };
    if feature_root < 0 { feature_root = create_feature_node(); }
    if feature_nodes[feature_root].count == 3 {
        let parent = create_feature_node();
        feature_nodes[parent].children[0] = feature_root;
        feature_root = parent;
        split_feature_child(parent, 0);
    }

    var node = feature_root;
    while true {
        var slot = feature_slot(node, key);
        let child = feature_nodes[node].children[slot];
        if child < 0 {
            var index = feature_nodes[node].count;
            while index > slot {
                feature_nodes[node].keys[index] = feature_nodes[node].keys[index - 1];
                index--;
            }
            feature_nodes[node].keys[slot] = binding;
            feature_nodes[node].count++;
            return;
        }
        if feature_nodes[child].count == 3 {
            split_feature_child(node, slot);
            if feature_order(key, feature_key(feature_nodes[node].keys[slot])) > 0 { slot++; }
        }
        node = feature_nodes[node].children[slot];
    }
}
