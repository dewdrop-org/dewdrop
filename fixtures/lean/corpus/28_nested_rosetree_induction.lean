-- Corpus 28: Strictly-Positive Nested Inductives (`RoseTree`, `OptChain`, `Tree2`)

inductive CorpOptChain (α : Type) where
  | stop : CorpOptChain α
  | next : α → Option (CorpOptChain α) → CorpOptChain α

inductive CorpRose (α : Type) where
  | leaf : α → CorpRose α
  | branch : α → List (CorpRose α) → CorpRose α

def corpChain0 : CorpOptChain Nat :=
  CorpOptChain.stop

def corpChain1 : CorpOptChain Nat :=
  CorpOptChain.next 1 Option.none

def corpChain2 : CorpOptChain Nat :=
  CorpOptChain.next 2 (Option.some corpChain1)

def corpRoseLeaf : CorpRose Nat :=
  CorpRose.leaf 10

def corpRoseTree : CorpRose Nat :=
  CorpRose.branch 1 (List.cons (CorpRose.leaf 2) (List.cons (CorpRose.leaf 3) List.nil))

theorem corp_chain_refl : corpChain2 = corpChain2 := rfl
theorem corp_rose_refl : corpRoseTree = corpRoseTree := rfl
theorem corp_chain_ne_refl : corpChain0 = CorpOptChain.stop := rfl

#check corpChain2
#check corpRoseTree
