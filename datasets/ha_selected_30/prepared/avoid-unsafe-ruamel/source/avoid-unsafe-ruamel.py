from ruamel.yaml import YAML

                       
y1 = YAML()  # default is 'rt'

                       
y2 = YAML(typ='rt')

                       
y3 = YAML(typ='safe')

                           
y3 = YAML(typ='unsafe')

                           
y4 = YAML(typ='base')
