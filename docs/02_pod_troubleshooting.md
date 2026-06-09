# Kubernetes Pod Troubleshooting Playbook

## First — get the full picture
```bash
kubectl get pods -n <namespace>           # spot the bad status
kubectl describe pod <pod-name> -n <ns>   # events section is most useful
kubectl logs <pod-name> -n <ns>           # app-level errors
kubectl logs <pod-name> -n <ns> --previous  # logs from crashed container
```

## Status meanings

| Status | Meaning | Start here |
|---|---|---|
| Pending | Not scheduled yet | `describe pod` → Events |
| CrashLoopBackOff | Container keeps crashing | `logs --previous` |
| ImagePullBackOff | Can't pull image | Check image name and registry credentials |
| OOMKilled | Out of memory | Increase memory limit or fix memory leak |
| Terminating (stuck) | Finalizer blocking deletion | Force delete (see below) |

## CrashLoopBackOff
Container starts then immediately crashes. Kubernetes backs off the restart exponentially.
```bash
kubectl logs <pod> --previous    # what did it print before dying?
kubectl describe pod <pod>       # check Exit Code in Last State
```
Exit code 1 = app error. Exit code 137 = OOMKilled. Exit code 139 = segfault.

## ImagePullBackOff
```bash
kubectl describe pod <pod>    # look for "Failed to pull image" in Events
# Fix 1: typo in image name — edit deployment
kubectl set image deployment/<name> <container>=<correct-image>
# Fix 2: private registry — create imagePullSecret
kubectl create secret docker-registry regcred \
  --docker-server=<registry> --docker-username=<user> --docker-password=<pass>
```

## Pod stuck in Terminating
```bash
# Force delete — skips graceful shutdown
kubectl delete pod <pod> --grace-period=0 --force -n <ns>
# If still stuck, a finalizer is blocking — find and remove it
kubectl patch pod <pod> -p '{"metadata":{"finalizers":[]}}' --type=merge
```

## Pod not scheduling (Pending)
```bash
kubectl describe pod <pod>    # Events: "Insufficient cpu" or "no nodes match"
kubectl get nodes             # any nodes NotReady?
kubectl describe node <node>  # check Conditions and Allocatable resources
```

## Resource issues
```bash
kubectl top pods -n <ns>      # current CPU/memory usage (requires metrics-server)
kubectl top nodes
```
If OOMKilled repeatedly, increase the memory limit in the pod spec:
```yaml
resources:
  limits:
    memory: "512Mi"
  requests:
    memory: "256Mi"
```
