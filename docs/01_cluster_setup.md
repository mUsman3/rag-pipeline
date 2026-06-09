# Kubernetes Cluster Setup Playbook

## Prerequisites
- All nodes running Ubuntu 22.04
- Minimum specs: 2 CPU, 2GB RAM per node
- Swap disabled on all nodes: `swapoff -a`
- Ports 6443, 2379-2380, 10250-10252 open on control plane

## Step 1 — Install containerd
```bash
apt-get install -y containerd
mkdir -p /etc/containerd
containerd config default | tee /etc/containerd/config.toml
systemctl restart containerd && systemctl enable containerd
```

## Step 2 — Install kubeadm, kubelet, kubectl
```bash
apt-get update && apt-get install -y apt-transport-https curl
curl -s https://packages.cloud.google.com/apt/doc/apt-key.gpg | apt-key add -
apt-get install -y kubelet kubeadm kubectl
apt-mark hold kubelet kubeadm kubectl
```

## Step 3 — Initialize control plane
```bash
kubeadm init --pod-network-cidr=10.244.0.0/16
mkdir -p $HOME/.kube
cp -i /etc/kubernetes/admin.conf $HOME/.kube/config
```

## Step 4 — Install CNI (Flannel)
```bash
kubectl apply -f https://raw.githubusercontent.com/flannel-io/flannel/master/Documentation/kube-flannel.yml
```

## Step 5 — Join worker nodes
Run the `kubeadm join` command printed after init on each worker node.
Save it — it expires after 24 hours.

## Verify cluster
```bash
kubectl get nodes        # all nodes should show Ready
kubectl get pods -A      # all system pods should be Running
```

## Common init failures
- **CRI not found**: containerd socket missing, restart containerd
- **Port in use**: check `netstat -tulnp | grep 6443`
- **Swap still on**: `cat /proc/swaps` should be empty
