/**
 * @name Target is declared in package demo
 * @description Identifies a class named Target whose containing package is demo.
 * @kind problem
 * @problem.severity warning
 * @id java/metaop-017
 */

import java

from Class c
where c.getName() = "Target" and c.getPackage().getName() = "demo"
select c, "Class Target is declared in package demo."

