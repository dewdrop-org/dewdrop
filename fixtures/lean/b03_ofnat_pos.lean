instance : OfNat Bool (1) where
  ofNat := true

def b03_ofnat_one_ok : Bool := 1

section
local instance : OfNat Bool 0 where
  ofNat := false

def b03_ofnat_local_inside_ok : Bool := 0
end
