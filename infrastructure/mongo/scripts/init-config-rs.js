const admin = db.getSiblingDB("admin");

const config = {
    _id: "configRS",
    configsvr: true,
    members: [
        {
            _id: 0,
            host: "mongodb-config:27019",
        },
    ],
};

// Сразу пытаемся инициализировать Replica Set.
try {
    const result = admin.runCommand({
        replSetInitiate: config,
    });

    if (result.ok !== 1) {
        throw new Error(JSON.stringify(result));
    }

    print("Replica Set initialization requested.");
} catch (error) {
    // Код 23 означает, что Replica Set уже инициализирован.
    if (
        error.code !== 23 &&
        error.codeName !== "AlreadyInitialized"
    ) {
        throw error;
    }

    print("Replica Set is already initialized.");
}

// Ждём, пока узел станет PRIMARY.
const timeout = 60_000;
const startedAt = Date.now();

while (Date.now() - startedAt < timeout) {
    const hello = admin.runCommand({
        hello: 1,
    });

    if (
        hello.setName === "configRS" &&
        hello.isWritablePrimary === true
    ) {
        print("Config Server Replica Set is PRIMARY.");
        quit(0);
    }

    sleep(1000);
}

throw new Error(
    "Config Server Replica Set did not become PRIMARY within 60 seconds."
);