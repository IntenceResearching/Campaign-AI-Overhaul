    {
        default = 2,
        label = "Idle non-factory structure auto-upgrade",
        help = "Sequential upgrades of owned named BaseManager structures using merged blueprint General.UpgradesTo and CanBuild. Supports canonical mod upgrade chains without PBM entries or hardcoded IDs. Leaves explicit map UpgradeTable requests alone. Does not choose alternative branches, enhancements or script-only upgrades. Requires a staffed nonzero engineer quota. Custom replacement states/tracking may require adapters.",
        key = 'CoopStructureAutoUpgrade',
        values = {
            { text = "Disabled", help = "Do not request extra non-factory upgrades; existing orders and mission upgrades remain unchanged.", key = 1 },
            { text = "Enabled", help = "Allow budgeted canonical blueprint upgrades for named BaseManager structures.", key = 2 },
        },
    },
