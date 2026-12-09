/**
 * @name Get the return type of a method
 * @description Finds method C.m when its declared return type is java.lang.String.
 * @kind problem
 * @id java_metaop_069
 */
import java

from Method m
where
  m.getName() = "m" and
  m.getDeclaringType().hasName("C") and
  m.getReturnType() instanceof RefType and
  m.getReturnType().(RefType).hasName("String") and
  m.getReturnType().(RefType).getPackage().getName() = "java.lang"
select m, "Method has return type java.lang.String."
