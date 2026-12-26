-- {"order":3,"file":"","version":0,"arguments":[]}
if mympd_arguments.Mood then
    return "You chose " .. mympd_arguments.Mood .. " for " .. mympd_arguments.Who
end
return mympd.dialog("How do you feel?", {
    { name = "Mood", type = "select", value = { "calm", "loud" }, displayValue = { "Quiet evening", "Party" }, defaultValue = "loud" },
    { name = "Who", type = "text", value = "everyone", defaultValue = "" },
}, "AskMe")
