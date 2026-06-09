# Kubernetes Networking Playbook

## Core concepts
- Every pod gets its own IP — no NAT between pods on the same cluster
- Services provide a stable IP/DNS in front of changing pod IPs
- kube-dns resolves `<service>.<namespace>.svc.cluster.local`

## Service types

| Type | Use case |
|---|---|
| ClusterIP | Internal only (default) |
| NodePort | Expose on every node's IP at a static port (30000-32767) |
| LoadBalancer | Cloud provider creates an external LB |
| ExternalName | DNS alias to an external hostname |

## Expose a deployment
```bash
# ClusterIP (internal)
kubectl expose deployment my-app --port=80 --target-port=8080

# LoadBalancer (external, cloud only)
kubectl expose deployment my-app --type=LoadBalancer --port=80 --target-port=8080
kubectl get svc my-app    # wait for EXTERNAL-IP column to populate
```

## DNS inside the cluster
```bash
# Test DNS resolution from a debug pod
kubectl run -it --rm debug --image=busybox --restart=Never -- nslookup my-app.default.svc.cluster.local

# Short form works within same namespace
nslookup my-app
```

## Ingress — HTTP routing to multiple services
Requires an ingress controller (nginx is most common).
```bash
# Install nginx ingress controller
kubectl apply -f https://raw.githubusercontent.com/kubernetes/ingress-nginx/main/deploy/static/provider/cloud/deploy.yaml
```

```yaml
apiVersion: networking.k8s.io/v1
kind: Ingress
metadata:
  name: my-ingress
  annotations:
    nginx.ingress.kubernetes.io/rewrite-target: /
spec:
  rules:
  - host: myapp.example.com
    http:
      paths:
      - path: /api
        pathType: Prefix
        backend:
          service:
            name: api-service
            port:
              number: 80
      - path: /
        pathType: Prefix
        backend:
          service:
            name: frontend-service
            port:
              number: 80
```

## Network Policies — restrict traffic between pods
By default all pods can talk to each other. NetworkPolicy lets you lock that down.
```yaml
# Allow only pods with label app=frontend to reach app=backend on port 8080
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: backend-allow-frontend
spec:
  podSelector:
    matchLabels:
      app: backend
  ingress:
  - from:
    - podSelector:
        matchLabels:
          app: frontend
    ports:
    - port: 8080
```

## Troubleshooting network issues
```bash
# Can pods reach each other?
kubectl exec -it <pod-a> -- curl http://<pod-b-ip>:8080

# Is the service routing correctly?
kubectl get endpoints <service-name>    # should list pod IPs, not empty

# DNS not resolving?
kubectl exec -it <pod> -- nslookup kubernetes.default   # baseline DNS test
kubectl logs -n kube-system -l k8s-app=kube-dns         # coredns logs

# Check if NetworkPolicy is blocking traffic
kubectl get networkpolicy -A    # list all policies
```
