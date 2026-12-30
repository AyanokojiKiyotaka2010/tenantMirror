# 0004: Secret handling
Status: proposed

Decision: store references (environment variable or mounted file) by default.
Persisted secrets, if added, use authenticated encryption with a key mounted from outside the database.
Cost: the operator manages the values; key rotation needs its own procedure.
