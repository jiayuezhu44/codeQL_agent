/**
 * @name Check whether a field has a boxed primitive type
 * @description Identifies fields declared with a Java boxed primitive type.
 * @kind problem
 * @id java_metaop_134
 */
import java

predicate isBoxedPrimitiveType(Type t) {
  exists(RefType r |
    t = r and
    (
      r.hasQualifiedName("java.lang", "Boolean") or
      r.hasQualifiedName("java.lang", "Byte") or
      r.hasQualifiedName("java.lang", "Character") or
      r.hasQualifiedName("java.lang", "Short") or
      r.hasQualifiedName("java.lang", "Integer") or
      r.hasQualifiedName("java.lang", "Long") or
      r.hasQualifiedName("java.lang", "Float") or
      r.hasQualifiedName("java.lang", "Double")
    )
  )
}

from FieldDeclaration field, Field f
where field.getAField() = f and isBoxedPrimitiveType(f.getType())
select f, "Field has a boxed primitive type."
