
stats = {}

def statistics(data):
    name =  data["name"]

    if name in stats:
        stats[name]["content"].append(data["content"])

    else:
        stats[name] = {
            "name": name,
            "content": [data["content"]]
        } 
        