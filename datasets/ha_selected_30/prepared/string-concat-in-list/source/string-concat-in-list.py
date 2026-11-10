                              
bad = ["123" "456" "789"]

                              
bad = ["123" f"{456}" "789"]

bad = [
                                  
    "abc"
    "cde"
    "efg",
    "hijk"
]

bad = [
    "abc",
                                  
    "cde"
    "efg"
    "hijk"
]

bad = [
    "abc",
                                  
    "cde"
    f"efg"
    "hijk"
]

bad = {
                                  
    "abc"
    "cde"
    "efg",
    "hijk"
}

good = {
    "key1": "value1",
                              
    "key2": "value2"
    "value2 continuation",
    "key3": "value3",
}

good = {
    "key1": "value1",
                              
    "key2": "value2 {}"
    .format("value2 continuation"),
    "key3": "value3",
}

                          
good = ["123"]

                          
good = [123, 456]

                          
good = ["123", "456"]

                          
good = [f"123"]

                          
good = [f"{123}"]

                          
good = ["123", f"{456}"]
