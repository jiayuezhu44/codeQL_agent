/**
 * @name Get one direct subtype
 * @description Identifies a class that directly extends another declared class.
 * @kind problem
 * @id java_metaop_371
 */
import java

from Class subclass, ClassOrInterface superclass, TypeAccess extendsType
where
  subclass.getASourceSupertype() = superclass and
  extendsType.getParent() = subclass and
  extendsType.getType() = superclass
select subclass, "This class is a direct subtype of " + superclass.getName() + "."
