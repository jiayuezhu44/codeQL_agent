                                  
if record and record == 0:
    print("hello, this will never happen")

                              
if record is not None and record == 0:
    print("this is fine")

                                  
if record.a and record.a == 0:
    print("Not reachable")

                                  
if record.a.get("H") and record.a["H"] == 0:
    print("Not reachable")

                              
if record.a.get("I") and record.a["J"] == 0:
    print("This is also fine")