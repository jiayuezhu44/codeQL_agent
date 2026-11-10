import python

from Name firstName, Name secondName, Scope sharedScope
where
  // MAIN: both selected Name expressions reach the same lexical Scope.
  firstName.getScope() = sharedScope and
  // C1: caller-specified first name.
  firstName.getId() = "<TARGET_FIRST_VARIABLE_NAME>" and
  // C2: a distinct caller-specified second name reaches that same Scope.
  secondName.getScope() = sharedScope and
  secondName.getId() = "<TARGET_SECOND_VARIABLE_NAME>" and
  firstName != secondName
select firstName, secondName, "The specified AST name nodes occur in the same lexical scope."
