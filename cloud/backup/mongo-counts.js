var result = {version: db.version(), databases: {}};
['open5gs', 'netlabs_messaging'].forEach(function(name) {
    var database = db.getSiblingDB(name), counts = {};
    database.getCollectionInfos({type: 'collection'}).sort(function(a, b) {
        return a.name.localeCompare(b.name);
    }).forEach(function(c) {
        counts[c.name] = database.getCollection(c.name).countDocuments({});
    });
    result.databases[name] = counts;
});
print(JSON.stringify(result));
