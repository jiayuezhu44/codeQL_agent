/**
 * @name Import statement uses an explicit alias
 * @description Finds import aliases that contain a source-level as-name.
 * @kind table
 */

import python

from Alias a, Expr aliasName
where
  aliasName = a.getAsname() and
  // C1: generated Alias nodes also model unaliased imports, so require the
  // as-name expression to start after the imported value.
  aliasName.getLocation().getStartColumn() > a.getLocation().getStartColumn()
select a, aliasName, "Import uses an explicit alias."
