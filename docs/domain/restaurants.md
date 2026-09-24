# Restaurants

Owns restaurant setup and the tenant root. A restaurant belongs to one identity user; management APIs expose only restaurants owned by the authenticated user.

Restaurant ownership remains the authoritative `Restaurant.owner` relationship. Memberships add scoped `manager` and `staff` roles without transferring ownership. Owners manage memberships; managers can view them; staff cannot manage membership. Menu management remains owner-only in this phase.
