-- Wave A Negative 5: `open Ns in` must NOT leak namespace into subsequent declarations
namespace HiddenNs
def secret : Nat := 42
end HiddenNs

open HiddenNs in
def okUse : Nat := secret

def leakedUse : Nat := secret
