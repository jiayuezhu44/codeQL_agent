import python

from Name ref, Variable target
where
  ref.uses(target) and
  // C1: replace the placeholder with the requested variable name.
  target.getId() = "<TARGET_VARIABLE_NAME>"
select ref, target, "Reference resolves to the specified variable definition."
