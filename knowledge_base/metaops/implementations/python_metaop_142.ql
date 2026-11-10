import python

from Name deletion, Variable v
where
  // MAIN: resolve the name expression to its variable.
  v = deletion.getVariable() and
  // C1: require the name expression to occur in deletion context.
  deletion.isDeletion()
select v, deletion, "Variable access is a deletion."
