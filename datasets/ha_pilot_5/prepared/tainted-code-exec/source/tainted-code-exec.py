def handler(event, context):
                          
    exec("x = 1; x = x + 2")

    blah1 = "import requests; r = requests.get('https://example.com')"
                          
    exec(blah1)

    dynamic1 = "import requests; r = requests.get('{}')"
                              
    exec(dynamic1.format(event['url']))

                          
    eval("x = 1; x = x + 2")

    blah2 = "import requests; r = requests.get('https://example.com')"
                          
    eval(blah2)

    dynamic2 = "import requests; r = requests.get('{}')"
                              
    eval(dynamic2.format(event['url']))
