// Wave 2 fixture: generic `impl<T> Struct<T>`, default trait methods (static &
// `dyn Trait`), associated types (`Self::Item`, `<T as Trait>::Item`) &
// associated constants (`Self::SCALE`, `Type::SCALE`), operator traits (`Add`,
// `Sub`, `Neg`, `Deref`, `Index`, `PartialEq`), `From`/`Into`, and auto
// `#[derive(Default, PartialEq, Clone)]`.

// 1. Generic struct + generic `impl<T>` + generic trait impl
#[derive(Copy, Clone)]
pub struct Wrapper<T> {
    pub val: T,
}

impl<T> Wrapper<T> {
    pub fn new(v: T) -> Self {
        Self { val: v }
    }

    pub fn get(&self) -> T {
        self.val
    }

    pub fn set(&mut self, v: T) {
        self.val = v;
    }
}

// 2. Trait with inherited default methods + override + `dyn Trait` vtable dispatch
pub trait Scorable {
    fn base(&self) -> i64;

    fn doubled(&self) -> i64 {
        self.base() * 2
    }

    fn bonus(&self) -> i64 {
        self.doubled() + 10
    }
}

pub struct Player {
    pub pts: i64,
}

impl Scorable for Player {
    fn base(&self) -> i64 {
        self.pts
    }
}

pub struct Boss {
    pub pts: i64,
}

impl Scorable for Boss {
    fn base(&self) -> i64 {
        self.pts
    }

    fn doubled(&self) -> i64 {
        self.pts * 3
    }
}

fn eval_dyn_score(s: &dyn Scorable) -> i64 {
    s.bonus()
}

// 3. Associated types (`Self::Item`, `<T as Trait>::Item`) + associated constants
pub trait Producer {
    type Item;
    fn produce(&self) -> Self::Item;
}

pub struct Counter {
    pub n: i64,
}

impl Producer for Counter {
    type Item = i64;
    const SCALE: i64 = 10;

    fn produce(&self) -> Self::Item {
        self.n * Self::SCALE
    }
}

fn add_produced(a: <Counter as Producer>::Item, b: i64) -> i64 {
    a + b
}

// 4. Operator traits (`Add`, `Sub`, `Neg`, `Deref`, `Index`) + auto `#[derive(Default, PartialEq, Clone)]`
#[derive(Copy, Clone, Default, PartialEq)]
pub struct Vec2 {
    pub x: i64,
    pub y: i64,
}

impl Add for Vec2 {
    type Output = Vec2;
    fn add(self, rhs: Vec2) -> Vec2 {
        Vec2 { x: self.x + rhs.x, y: self.y + rhs.y }
    }
}

impl Sub for Vec2 {
    type Output = Vec2;
    fn sub(self, rhs: Vec2) -> Vec2 {
        Vec2 { x: self.x - rhs.x, y: self.y - rhs.y }
    }
}

impl Neg for Vec2 {
    type Output = Vec2;
    fn neg(self) -> Vec2 {
        Vec2 { x: -self.x, y: -self.y }
    }
}

pub struct SmartCell {
    pub inner: i64,
}

impl Deref for SmartCell {
    type Target = i64;
    fn deref(&self) -> &i64 {
        &self.inner
    }
}

pub struct Vec4 {
    pub data: [i64; 4],
}

impl Index for Vec4 {
    type Output = i64;
    fn index(&self, idx: usize) -> &i64 {
        &self.data[idx]
    }
}

// 5. `From` / `Into` conversion traits
#[derive(Copy, Clone, PartialEq)]
pub struct Meters {
    pub v: i64,
}

impl From for Meters {
    fn from(raw: i64) -> Self {
        Meters { v: raw * 100 }
    }
}

// 6. `proc_macro::TokenTree` inspected inside `FeCtVm`!
#[proc_macro]
pub fn tt_count_kinds(input: TokenStream) -> TokenStream {
    let mut idents: u64 = 0;
    let mut groups: u64 = 0;
    let mut puncts: u64 = 0;
    let mut lits: u64 = 0;
    for tt in input.into_iter() {
        match tt {
            TokenTree::Ident(_id) => { idents = idents + 1; }
            TokenTree::Group(g) => {
                if g.delimiter() == Delimiter::Parenthesis {
                    groups = groups + 10;
                } else if g.delimiter() == Delimiter::Bracket {
                    groups = groups + 100;
                } else {
                    groups = groups + 1;
                }
                let inner = g.stream();
                for sub in inner {
                    match sub {
                        TokenTree::Literal(_l) => { lits = lits + 1; }
                        TokenTree::Ident(_i2) => { idents = idents + 1; }
                        _ => {}
                    }
                }
            }
            TokenTree::Punct(p) => {
                if p.as_char() == '+' {
                    puncts = puncts + 1;
                }
            }
            TokenTree::Literal(_l) => { lits = lits + 1; }
        }
    }
    let total = idents * 1000 + groups + puncts * 10 + lits;
    let out = TokenStream::new();
    out.push_u64(total);
    out.push_str("i64")
}

fn test_generic_impl() -> bool {
    let mut wi = Wrapper::<i64>::new(17);
    if wi.get() != 17 { return false; }
    wi.set(42);
    if wi.get() != 42 { return false; }

    let wu = Wrapper::<u32>::new(99u32);
    wu.get() == 99u32
}

fn test_traits_and_defaults() -> bool {
    let p = Player { pts: 15 };
    let b = Boss { pts: 15 };
    // Player inherits doubled (30) and bonus (40)
    if p.doubled() != 30 || p.bonus() != 40 { return false; }
    // Boss overrides doubled (45) and inherits bonus (55)
    if b.doubled() != 45 || b.bonus() != 55 { return false; }
    // Dynamic dispatch through `&dyn Scorable` vtable uses inherited default methods!
    if eval_dyn_score(&p) != 40 { return false; }
    if eval_dyn_score(&b) != 55 { return false; }
    true
}

fn test_assoc_types_and_consts() -> bool {
    let c = Counter { n: 7 };
    let v: <Counter as Producer>::Item = c.produce();
    if v != 70 { return false; }
    if Counter::SCALE != 10 { return false; }
    add_produced(v, Counter::SCALE) == 80
}

fn test_ops_and_derives() -> bool {
    let a = Vec2 { x: 3, y: 4 };
    let b = Vec2 { x: 10, y: 20 };
    let sum = a + b;
    let diff = b - a;
    let neg_a = -a;
    if sum != (Vec2 { x: 13, y: 24 }) { return false; }
    if diff != (Vec2 { x: 7, y: 16 }) { return false; }
    if neg_a != (Vec2 { x: -3, y: -4 }) { return false; }
    if a == b { return false; }

    let z1 = Vec2::default();
    let z2: Vec2 = Default::default();
    if z1 != z2 || z1.x != 0 || z1.y != 0 { return false; }

    let c = a.clone();
    if c != a { return false; }

    let sc = SmartCell { inner: 123 };
    if *sc != 123 { return false; }

    let v4 = Vec4 { data: [11, 22, 33, 44] };
    if v4[0] != 11 || v4[2] != 33 || v4[3] != 44 { return false; }

    let m1 = Meters::from(5);
    let m2: Meters = 5i64.into();
    if m1 != m2 || m1.v != 500 { return false; }

    true
}

fn test_token_tree_pm() -> bool {
    // 2 top-level idents (`alpha`, `beta`) + 1 inner ident (`gamma`) = 3 idents -> 3000
    // 1 paren group (10) + 1 bracket group (100) = 110
    // 1 `+` punct = 10
    // 1 top-level literal (`7`) + 2 inner literals (`1`, `2`) = 3 lits -> 3
    // Expected: 3000 + 110 + 10 + 3 = 3123
    let score = tt_count_kinds!(alpha + (gamma 1) [2] beta 7);
    score == 3123
}

pub fn main() -> i32 {
    if !test_generic_impl() { return 1; }
    if !test_traits_and_defaults() { return 2; }
    if !test_assoc_types_and_consts() { return 3; }
    if !test_ops_and_derives() { return 4; }
    if !test_token_tree_pm() { return 5; }
    0
}
