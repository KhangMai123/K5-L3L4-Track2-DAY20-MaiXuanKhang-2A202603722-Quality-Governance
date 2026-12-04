package orders_authz

import rego.v1

default allow := false

known_principal if {
	is_object(input.principal)
	identity := object.get(input.principal, "principal_id", "")
	is_string(identity)
	identity != ""
	identity == object.get(input.request, "principal_id", "")
}

valid_region if {
	assigned := input.principal.region
	assigned in {"NORTH", "CENTRAL", "SOUTH"}
	assigned == input.request.region
}

reason := "UNKNOWN_PRINCIPAL" if {
	not known_principal
} else := "ROLE_DENIED" if {
	object.get(input.principal, "role", "") != "agent"
} else := "ACTION_DENIED" if {
	object.get(input.request, "action", "") != "read"
} else := "RESOURCE_DENIED" if {
	object.get(input.request, "resource", "") != "orders_agent"
} else := "REGION_DENIED" if {
	not valid_region
} else := "ALLOW_REGION"

allow if reason == "ALLOW_REGION"

region := input.principal.region if allow
