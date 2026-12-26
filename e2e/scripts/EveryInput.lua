-- {"order":2,"file":"","version":0,"arguments":["Name","Secret|password","Loud|checkbox","Token|hidden","Room|select;Kitchen;Living room","Speed|radio;slow;fast","Days|list;Mon;Tue;Wed"]}
local keys = { "Name", "Secret", "Loud", "Token", "Room", "Speed", "Days" }
local parts = {}
for _, key in ipairs(keys) do
    table.insert(parts, key .. "=" .. tostring(mympd_arguments[key]))
end
return table.concat(parts, ", ")
