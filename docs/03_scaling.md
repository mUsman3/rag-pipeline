# Kubernetes Scaling Playbook

## Manual scaling
```bash
# Scale a deployment immediately
kubectl scale deployment <name> --replicas=5 -n <ns>

# Check rollout
kubectl rollout status deployment/<name> -n <ns>
```

## Horizontal Pod Autoscaler (HPA)
Automatically scales pod count based on CPU or memory.

### Prerequisite: metrics-server must be running
```bash
kubectl apply -f https://github.com/kubernetes-sigs/metrics-server/releases/latest/download/components.yaml
kubectl get deployment metrics-server -n kube-system  # verify Running
```

### Create an HPA
```bash
# Scale between 2-10 pods, target 60% CPU utilization
kubectl autoscale deployment <name> --min=2 --max=10 --cpu-percent=60
kubectl get hpa    # watch TARGETS column — shows current / target
```

### HPA via YAML (preferred for GitOps)
```yaml
apiVersion: autoscaling/v2
kind: HorizontalPodAutoscaler
metadata:
  name: my-app-hpa
spec:
  scaleTargetRef:
    apiVersion: apps/v1
    kind: Deployment
    name: my-app
  minReplicas: 2
  maxReplicas: 10
  metrics:
  - type: Resource
    resource:
      name: cpu
      target:
        type: Utilization
        averageUtilization: 60
```

## Vertical Pod Autoscaler (VPA)
Adjusts CPU/memory requests automatically. Do not use VPA and HPA on the same metric.
```bash
# Install VPA
kubectl apply -f https://github.com/kubernetes/autoscaler/releases/latest/download/vertical-pod-autoscaler.yaml

# Create VPA in recommendation-only mode first (won't restart pods)
kubectl apply -f - <<EOF
apiVersion: autoscaling.k8s.io/v1
kind: VerticalPodAutoscaler
metadata:
  name: my-app-vpa
spec:
  targetRef:
    apiVersion: apps/v1
    kind: Deployment
    name: my-app
  updatePolicy:
    updateMode: "Off"  # change to Auto when ready
EOF

kubectl describe vpa my-app-vpa    # see recommended requests
```

## Cluster Autoscaler
Adds/removes nodes when pods can't be scheduled or nodes are underutilized.
Configure at the cloud provider level (EKS, GKE, AKS each have their own setup).
Key annotation to prevent a node from being scaled down:
```bash
kubectl annotate node <node> cluster-autoscaler.kubernetes.io/scale-down-disabled=true
```

## Scaling troubleshooting
- **HPA shows `<unknown>` in TARGETS**: metrics-server not running or pods missing resource requests
- **HPA not scaling up**: check `kubectl describe hpa` for events
- **Pods pending after scale-up**: cluster out of node capacity, check cluster autoscaler logs
