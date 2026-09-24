# Restaurants

Owns restaurant setup and the tenant root. A restaurant belongs to one identity user; management APIs expose only restaurants owned by the authenticated user.

Restaurant ownership remains the authoritative `Restaurant.owner` relationship. Memberships add scoped `manager` and `staff` roles without transferring ownership. Owners manage memberships; managers can view them; staff cannot manage membership. Menu management remains owner-only in this phase.

Restaurant tables belong to a single restaurant and use a restaurant-scoped table number with a positive capacity. Owners and managers manage tables; staff can only view them. Status is manually managed in this phase and has no reservation or order automation.
