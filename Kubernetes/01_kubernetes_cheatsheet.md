# Kubernetes Cheat Sheet

Kubernetes is used to **orchestrate containerized applications**.

---

# 1. Cluster Information

Check cluster info

~~~bash
kubectl cluster-info
~~~

Check nodes

~~~bash
kubectl get nodes
~~~

---

# 2. Pods

List pods

~~~bash
kubectl get pods
~~~

Describe pod

~~~bash
kubectl describe pod pod_name
~~~

Delete pod

~~~bash
kubectl delete pod pod_name
~~~

View logs

~~~bash
kubectl logs pod_name
~~~

Execute command inside pod

~~~bash
kubectl exec -it pod_name -- bash
~~~

---

# 3. Deployments

Create deployment

~~~bash
kubectl create deployment nginx --image=nginx
~~~

List deployments

~~~bash
kubectl get deployments
~~~

Scale deployment

~~~bash
kubectl scale deployment nginx --replicas=3
~~~

Update image

~~~bash
kubectl set image deployment/nginx nginx=nginx:1.25
~~~

Delete deployment

~~~bash
kubectl delete deployment nginx
~~~

---

# 4. Services

List services

~~~bash
kubectl get svc
~~~

Expose deployment

~~~bash
kubectl expose deployment nginx --port=80 --type=NodePort
~~~

---

# 5. Namespaces

List namespaces

~~~bash
kubectl get namespaces
~~~

Create namespace

~~~bash
kubectl create namespace dev
~~~

Run pod in namespace

~~~bash
kubectl get pods -n dev
~~~

---

# 6. ConfigMaps and Secrets

Create configmap

~~~bash
kubectl create configmap app-config --from-file=config.properties
~~~

Create secret

~~~bash
kubectl create secret generic db-secret --from-literal=password=123
~~~

---

# 7. Apply YAML

Apply configuration

~~~bash
kubectl apply -f deployment.yaml
~~~

Delete resource

~~~bash
kubectl delete -f deployment.yaml
~~~

---

# 8. Classroom Lab: Configuration and Deployments

## Learning goals

By the end of the lab, students should be able to:

- Explain the difference between a Deployment and a StatefulSet.
- Supply non-sensitive settings through a ConfigMap and sensitive demo values through a Secret.
- Explain how a PersistentVolume (PV) and PersistentVolumeClaim (PVC) are bound.
- Verify that data survives a Pod replacement and that each StatefulSet replica gets its own claim.

## Before starting

Use a disposable local cluster such as minikube or kind. The static PV exercise below uses `hostPath`, which is for local learning only; it is not a production storage pattern. On a managed cluster, use the platform's supported storage provisioner instead. The StatefulSet exercise uses the cluster's default StorageClass for dynamic provisioning.

Create a namespace for the lab:

~~~bash
kubectl create namespace storage-lab
~~~

The commands below pass `-n storage-lab` explicitly, so they do not change your current kubectl context.

## Exercise 1: ConfigMap, Secret, and Deployment

Create configuration and fake credentials for the lab. Never use real credentials in a classroom exercise or commit them to source control.

~~~bash
kubectl create configmap lab-settings --from-literal=APP_ENV=training --from-literal=APP_NAME=demo -n storage-lab
kubectl create secret generic lab-credentials --from-literal=DB_USER=student --from-literal=DB_PASSWORD=not-a-real-password -n storage-lab
~~~

Ask students to inspect each object and explain which values are appropriate for a ConfigMap versus a Secret:

~~~bash
kubectl get configmap,secret -n storage-lab
kubectl describe configmap lab-settings -n storage-lab
kubectl describe secret lab-credentials -n storage-lab
~~~

Create a Deployment that consumes both objects:

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: lab-web
spec:
  replicas: 1
  selector:
    matchLabels:
      app: lab-web
  template:
    metadata:
      labels:
        app: lab-web
    spec:
      containers:
        - name: web
          image: nginx:stable
          ports:
            - containerPort: 80
          env:
            - name: APP_ENV
              valueFrom:
                configMapKeyRef:
                  name: lab-settings
                  key: APP_ENV
            - name: DB_USER
              valueFrom:
                secretKeyRef:
                  name: lab-credentials
                  key: DB_USER
            - name: DB_PASSWORD
              valueFrom:
                secretKeyRef:
                  name: lab-credentials
                  key: DB_PASSWORD
~~~

Save it as `lab-deployment.yaml` and apply it:

~~~bash
kubectl apply -f lab-deployment.yaml -n storage-lab
kubectl rollout status deployment/lab-web -n storage-lab
kubectl get deployment,pods -n storage-lab
kubectl exec deployment/lab-web -n storage-lab -- printenv APP_ENV
kubectl exec deployment/lab-web -n storage-lab -- printenv DB_USER
~~~

**Student tasks**

1. Change `APP_ENV` to `staging`, update the ConfigMap, and check whether the running container's environment variable changes.
2. Restart the Deployment and check the value again.
3. Scale the Deployment to three replicas and observe the Pods.

Update the ConfigMap with:

~~~bash
kubectl create configmap lab-settings --from-literal=APP_ENV=staging --from-literal=APP_NAME=demo -n storage-lab --dry-run=client -o yaml | kubectl apply -n storage-lab -f -
kubectl rollout restart deployment/lab-web -n storage-lab
kubectl rollout status deployment/lab-web -n storage-lab
~~~

**Teaching point:** Environment variables are set when a container starts. Updating the ConfigMap or Secret does not change environment variables in already-running containers; restart or roll out the Pods. Kubernetes Secret data is encoded, not automatically encrypted just because it is a Secret. Restrict access with RBAC and configure encryption at rest for real workloads.

## Exercise 2: Static PV and PVC

Ask students to predict what happens when the claim's requested size or access mode cannot be satisfied. Then save and apply this manifest as `lab-storage.yaml`:

~~~yaml
apiVersion: v1
kind: PersistentVolume
metadata:
  name: lab-static-pv
  labels:
    exercise: storage-lab
spec:
  capacity:
    storage: 1Gi
  accessModes:
    - ReadWriteOnce
  persistentVolumeReclaimPolicy: Retain
  storageClassName: ""
  hostPath:
    path: /mnt/data/storage-lab
    type: DirectoryOrCreate
---
apiVersion: v1
kind: PersistentVolumeClaim
metadata:
  name: lab-data
spec:
  accessModes:
    - ReadWriteOnce
  storageClassName: ""
  selector:
    matchLabels:
      exercise: storage-lab
  resources:
    requests:
      storage: 1Gi
~~~

~~~bash
kubectl apply -f lab-storage.yaml -n storage-lab
kubectl get pv
kubectl get pvc -n storage-lab
kubectl describe pvc lab-data -n storage-lab
~~~

The expected result is that the PV and PVC both become `Bound`. The PV is cluster-scoped; `-n storage-lab` creates the PVC in the lab namespace. The empty `storageClassName` and label selector make this claim bind to the static PV rather than a default dynamic provisioner.

**Student tasks**

1. Change the PVC request to `2Gi`. What status does the claim show, and why?
2. Restore the request to `1Gi` and apply the manifest again.
3. Explain the difference between a PV (available storage) and a PVC (a workload's request for storage).

## Exercise 3: Mount the claim in a Deployment

Update `lab-deployment.yaml` by adding the following two parts under the container and Pod template, respectively:

~~~yaml
          volumeMounts:
            - name: training-data
              mountPath: /usr/share/nginx/html/training-data
      volumes:
        - name: training-data
          persistentVolumeClaim:
            claimName: lab-data
~~~

Scale back to one replica before attaching the local `ReadWriteOnce` volume. Then apply the updated Deployment and write a file to the mounted directory:

~~~bash
kubectl scale deployment/lab-web --replicas=1 -n storage-lab
kubectl apply -f lab-deployment.yaml -n storage-lab
kubectl rollout status deployment/lab-web -n storage-lab
kubectl exec deployment/lab-web -n storage-lab -- sh -c "echo saved-by-student > /usr/share/nginx/html/training-data/marker.txt"
kubectl exec deployment/lab-web -n storage-lab -- cat /usr/share/nginx/html/training-data/marker.txt
~~~

Delete the Pod (not the Deployment), wait for its replacement, then read the file again:

~~~bash
kubectl delete pod -l app=lab-web -n storage-lab
kubectl get pods -w -n storage-lab
~~~

Stop watching with `Ctrl+C`, then run:

~~~bash
kubectl exec deployment/lab-web -n storage-lab -- cat /usr/share/nginx/html/training-data/marker.txt
~~~

**Discussion:** A Deployment replaces Pods, but a PVC can keep data beyond a Pod's lifetime. `ReadWriteOnce` describes how a volume may be mounted by nodes; it does not mean only one Pod can ever use it. Avoid using one RWO claim for a multi-node, scaled workload without understanding the storage driver's behavior.

## Exercise 4: StatefulSet and per-Pod storage

Ask students to compare stable Pod names and per-replica claims with the Deployment from the previous exercises. Save as `lab-statefulset.yaml`:

~~~yaml
apiVersion: v1
kind: Service
metadata:
  name: lab-db
spec:
  clusterIP: None
  selector:
    app: lab-db
  ports:
    - name: web
      port: 80
      targetPort: 80
---
apiVersion: apps/v1
kind: StatefulSet
metadata:
  name: lab-db
spec:
  serviceName: lab-db
  replicas: 2
  selector:
    matchLabels:
      app: lab-db
  template:
    metadata:
      labels:
        app: lab-db
    spec:
      containers:
        - name: web
          image: nginx:stable
          ports:
            - containerPort: 80
          volumeMounts:
            - name: data
              mountPath: /usr/share/nginx/html/data
  volumeClaimTemplates:
    - metadata:
        name: data
      spec:
        accessModes:
          - ReadWriteOnce
        resources:
          requests:
            storage: 1Gi
~~~

Apply and inspect the resources:

~~~bash
kubectl apply -f lab-statefulset.yaml -n storage-lab
kubectl rollout status statefulset/lab-db -n storage-lab
kubectl get statefulset,pods,pvc -n storage-lab
kubectl get service lab-db -n storage-lab
~~~

**Student tasks**

1. Identify the stable Pod names (`lab-db-0` and `lab-db-1`) and their separate PVCs (`data-lab-db-0` and `data-lab-db-1`).
2. Write different marker files to each Pod's data directory.
3. Delete `lab-db-0`, wait for it to return, and verify that its marker remains.
4. Scale the StatefulSet to three replicas and identify the new Pod and PVC.

~~~bash
kubectl exec lab-db-0 -n storage-lab -- sh -c "echo owned-by-zero > /usr/share/nginx/html/data/marker.txt"
kubectl exec lab-db-1 -n storage-lab -- sh -c "echo owned-by-one > /usr/share/nginx/html/data/marker.txt"
kubectl delete pod lab-db-0 -n storage-lab
kubectl get pods -w -n storage-lab
~~~

After `lab-db-0` is Ready, check its marker:

~~~bash
kubectl exec lab-db-0 -n storage-lab -- cat /usr/share/nginx/html/data/marker.txt
kubectl scale statefulset/lab-db --replicas=3 -n storage-lab
kubectl get pods,pvc -n storage-lab
~~~

Each claim created by `volumeClaimTemplates` is separate and normally persists if a StatefulSet Pod is recreated. The cluster needs a default StorageClass (or a suitable explicitly configured one) to dynamically provision these claims.

## Wrap-up questions

- Which object manages interchangeable replicas: a Deployment or a StatefulSet?
- Does deleting a Pod delete its PVC or the data in a bound PV?
- What is the difference between a ConfigMap and a Secret? Is Secret data automatically encrypted?
- Why is a headless Service used with this StatefulSet?
- What can cause a PVC to remain `Pending`?

## Cleanup

Delete the namespace and its namespaced lab resources, then remove the retained static PV:

~~~bash
kubectl delete namespace storage-lab
kubectl delete pv lab-static-pv
~~~

The `Retain` policy leaves the backing `hostPath` data on the cluster node; deleting the PV object does not erase that directory.
