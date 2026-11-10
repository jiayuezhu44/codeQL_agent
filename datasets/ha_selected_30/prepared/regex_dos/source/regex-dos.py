import re

redos = r"^(a+)+$"
regex = r"^[0-9]+$"

data = "foo"

                   
pattern = re.compile(redos)
pattern.search(data)

               
pattern = re.compile(regex)
pattern.search(data)

                   
pattern = re.compile(redos)
pattern.match(data)

               
pattern = re.compile(regex)
pattern.fullmatch(data)

               
pattern = re.compile(regex)
pattern.split(data)

                   
pattern = re.compile(redos)
pattern.findall(data)

               
pattern.escape(redos)

               
pattern = re.compile(redos)
pattern.purge()