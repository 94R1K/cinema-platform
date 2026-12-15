const adminDatabase = db.getSiblingDB("admin");

const shards = adminDatabase.runCommand({
    listShards: 1,
});

if (shards.ok !== 1) {
    throw new Error(`Не удалось получить список шардов: ${shards.errmsg}`);
}

const configShardExists = shards.shards.some(
    shard => shard._id === "config"
);

if (configShardExists) {
    print("Config Shard уже включен.");
} else {
    const result = adminDatabase.runCommand({
        transitionFromDedicatedConfigServer: 1,
    });

    if (result.ok !== 1) {
        throw new Error(`Ошибка включения Config Shard: ${result.errmsg}`);
    }

    print("Config Shard успешно включен.");
}
