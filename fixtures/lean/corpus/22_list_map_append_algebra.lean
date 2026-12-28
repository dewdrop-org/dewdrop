-- Corpus 22: Inductive `MyList` Structural Algebra in CIC
-- Proves `append` monoid laws (`nil_append`, `append_nil`, `append_assoc`) and `map` functor laws
-- directly via `MyList.rec` in `cic_kernel.dew`.

inductive MyList (α : Type) : Type where
  | nil : MyList α
  | cons : α → MyList α → MyList α

def myAppend {α : Type} (xs ys : MyList α) : MyList α :=
  @MyList.rec.{1} α (fun _ => MyList α) ys (fun hd _ acc => MyList.cons hd acc) xs

def myMap {α : Type} (f : α → α) (xs : MyList α) : MyList α :=
  @MyList.rec.{1} α (fun _ => MyList α) (@MyList.nil α) (fun hd _ acc => MyList.cons (f hd) acc) xs

theorem myAppend_nil_left {α : Type} (ys : MyList α) :
    myAppend (@MyList.nil α) ys = ys := by
  rfl

theorem myAppend_nil_right {α : Type} (xs : MyList α) :
    myAppend xs (@MyList.nil α) = xs :=
  @MyList.rec.{0} α (fun l => myAppend l (@MyList.nil α) = l)
    (Eq.refl (@MyList.nil α))
    (fun hd _ ih => congrArg (MyList.cons hd) ih)
    xs

theorem myAppend_assoc {α : Type} (xs ys zs : MyList α) :
    myAppend (myAppend xs ys) zs = myAppend xs (myAppend ys zs) :=
  @MyList.rec.{0} α (fun l => myAppend (myAppend l ys) zs = myAppend l (myAppend ys zs))
    (Eq.refl (myAppend ys zs))
    (fun hd _ ih => congrArg (MyList.cons hd) ih)
    xs

theorem myMap_id {α : Type} (xs : MyList α) :
    myMap (fun x : α => x) xs = xs :=
  @MyList.rec.{0} α (fun l => myMap (fun x : α => x) l = l)
    (Eq.refl (@MyList.nil α))
    (fun hd _ ih => congrArg (MyList.cons hd) ih)
    xs

theorem myMap_append {α : Type} (f : α → α) (xs ys : MyList α) :
    myMap f (myAppend xs ys) = myAppend (myMap f xs) (myMap f ys) :=
  @MyList.rec.{0} α (fun l => myMap f (myAppend l ys) = myAppend (myMap f l) (myMap f ys))
    (Eq.refl (myMap f ys))
    (fun hd _ ih => congrArg (MyList.cons (f hd)) ih)
    xs

#print myAppend_assoc
#print axioms myMap_append
