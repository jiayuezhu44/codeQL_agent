l  = list(range(100))
                                  
for i in l:
    print(i),
    print(l.pop(0))
    x = l.pop(0)
    print(x)

a = [1, 2, 3, 4]
                                  
for i in a:
    print(i)
    a.pop(0)

b = [1, 2, 3, 4]
                                  
for i in b:
    print(i)
    b.append(0)

c = []
                              
for i in range(5):
    print(i)
    c.append(i)

d = []
e = [1, 2, 3, 4]
                              
for i in e:
    print(i)
    d.append(i)

                                  
for i in e:
    if i == 1:
        e.remove(i)
