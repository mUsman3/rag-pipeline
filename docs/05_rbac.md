# Kubernetes RBAC Playbook

## Core concepts
- **ServiceAccount**: identity for a pod or process inside the cluster
- **Role / ClusterRole**: defines what actions are allowed on which resources
- **RoleBinding / ClusterRoleBinding**: attaches a role to a user, group, or ServiceAccount
- Role + RoleBinding = scoped to one namespace
- ClusterRole + ClusterRoleBinding = cluster-wide

## Check what you can do
```bash
kubectl auth can-i create pods                          # yes/no
kubectl auth can-i create pods --namespace production   # in a specific namespace
kubectl auth can-i --list                               # everything you're allowed to do
kubectl auth can-i get secrets --as=system:serviceaccount:default:my-app  # impersonate
```

## Create a Role (namespace-scoped)
```yaml
apiVersion: rbac.authorization.k8s.io/v1
kind: Role
metadata:
  name: pod-reader
  namespace: production
rules:
- apiGroups: [""]
  resources: ["pods", "pods/log"]
  verbs: ["get", "list", "watch"]
```

## Bind the Role to a ServiceAccount
```yaml
apiVersion: rbac.authorization.k8s.io/v1
kind: RoleBinding
metadata:
  name: pod-reader-binding
  namespace: production
subjects:
- kind: ServiceAccount
  name: my-app
  namespace: production
roleRef:
  kind: Role
  name: pod-reader
  apiGroup: rbac.authorization.k8s.io
```

## Create a ServiceAccount for a pod
```bash
kubectl create serviceaccount my-app -n production
```
Then reference it in your pod spec:
```yaml
spec:
  serviceAccountName: my-app
```

## ClusterRole — for cluster-wide or cross-namespace access
```yaml
apiVersion: rbac.authorization.k8s.io/v1
kind: ClusterRole
metadata:
  name: node-reader
rules:
- apiGroups: [""]
  resources: ["nodes"]
  verbs: ["get", "list", "watch"]
```

## Common built-in ClusterRoles
```bash
kubectl get clusterroles    # full list
# Most useful built-ins:
# view          — read-only access to most resources (no secrets)
# edit          — read/write to most resources (no RBAC changes)
# admin         — full namespace access including RBAC
# cluster-admin — unrestricted cluster-wide (use sparingly)
```

## Quick grant (imperative)
```bash
# Give a service account read-only view in a namespace
kubectl create rolebinding dev-view \
  --clusterrole=view \
  --serviceaccount=staging:my-app \
  --namespace=staging
```

## Troubleshooting RBAC
```bash
# "Forbidden" error — check what's missing
kubectl auth can-i <verb> <resource> --as=system:serviceaccount:<ns>:<sa>

# See all role bindings in a namespace
kubectl get rolebindings,clusterrolebindings -A \
  -o custom-columns='KIND:kind,NS:metadata.namespace,NAME:metadata.name,SA:subjects[*].name'

# Audit who has access to secrets cluster-wide
kubectl get clusterrolebindings -o json | \
  jq '.items[] | select(.roleRef.name=="cluster-admin") | .subjects'
```

## Least-privilege checklist
- Never use `cluster-admin` for application service accounts
- Avoid wildcards in verbs or resources (`*`)
- Prefer `view` / `edit` built-in roles over custom ones when they fit
- Audit bindings quarterly with `kubectl auth can-i --list`
