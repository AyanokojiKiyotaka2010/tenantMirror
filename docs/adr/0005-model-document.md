# 0005: Tenancy model stored as one validated document
Status: proposed

Decision: each environment holds its tenancy model as versioned JSON, validated on every write.
This differs from the spec's separate tables for tenants, principals, roles and resources.
Why: it is edited and snapshotted as a whole, and an execution needs an exact configuration snapshot.
Cost: no database foreign keys inside the model and no querying across models.
