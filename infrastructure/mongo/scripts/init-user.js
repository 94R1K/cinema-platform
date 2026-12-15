const users = [
    {
        database: process.env.UGC_DATABASE,
        username: process.env.UGC_USERNAME,
        password: process.env.UGC_PASSWORD,
        roles: ["readWrite"],
    },
];

const configuredUsers = users.filter(user => {
    const values = [user.database, user.username, user.password];
    const configuredCount = values.filter(Boolean).length;

    if (configuredCount === 0) {
        return false;
    }

    if (configuredCount !== values.length) {
        throw new Error(
            `Не все переменные окружения заданы для пользователя ${user.username ?? "unknown"}`
        );
    }

    return true;
});

if (configuredUsers.length === 0) {
    throw new Error("Не задана конфигурация пользователей MongoDB");
}

const createdUsers = new Set();

for (const user of configuredUsers) {
    const { database, username, password, roles = ["readWrite"] } = user;

    const userKey = `${database}:${username}`;

    if (createdUsers.has(userKey)) {
        throw new Error(`Пользователь ${username} в базе ${database} указан несколько раз`);
    }

    createdUsers.add(userKey);

    const appDatabase = db.getSiblingDB(database);

    const userRoles = roles.map(role => ({
        role,
        db: database,
    }));

    const existingUser = appDatabase.getUser(username);

    if (existingUser) {
        appDatabase.updateUser(username, {
            pwd: password,
            roles: userRoles,
        });

        print(`Пользователь ${username} в базе ${database} обновлен.`);
    } else {
        appDatabase.createUser({
            user: username,
            pwd: password,
            roles: userRoles,
        });

        print(`Пользователь ${username} в базе ${database} создан.`);
    }
}

print("Настройка пользователей MongoDB завершена.");
