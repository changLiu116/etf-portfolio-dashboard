apiVersion: v1
kind: Namespace
metadata:
  name: etf-dashboard-np
---
apiVersion: v1
kind: ServiceAccount
metadata:
  name: backend
  namespace: etf-dashboard-np
---
apiVersion: secrets-store.csi.x-k8s.io/v1
kind: SecretProviderClass
metadata:
  name: twelve-data
  namespace: etf-dashboard-np
spec:
  provider: aws
  parameters:
    region: us-east-2
    usePodIdentity: "true"
    objects: |
      - objectName: "etf-portfolio-dashboard-api-keys-np"
        objectType: "secretsmanager"
        jmesPath:
          - path: twelve_data_api_key
            objectAlias: twelve_data_api_key
  secretObjects:
    - secretName: etf-portfolio-dashboard-api-keys-np
      type: Opaque
      data:
        - objectName: twelve_data_api_key
          key: twelve_data_api_key
---
apiVersion: apps/v1
kind: Deployment
metadata:
  name: backend
  namespace: etf-dashboard-np
spec:
  replicas: 1
  progressDeadlineSeconds: 300
  strategy:
    type: RollingUpdate
    rollingUpdate:
      maxSurge: 1
      maxUnavailable: 0
  selector:
    matchLabels:
      app: backend
  template:
    metadata:
      labels:
        app: backend
    spec:
      serviceAccountName: backend
      containers:
        - name: backend
          image: __BACKEND_IMAGE__
          imagePullPolicy: IfNotPresent
          ports:
            - name: http
              containerPort: 8000
          env:
            - name: AWS_REGION
              value: us-east-2
            - name: DYNAMODB_TABLE_NAME
              value: etf-portfolio-dashboard-np
            - name: PORTFOLIO_ID
              value: default
            - name: TWELVE_DATA_API_KEY
              valueFrom:
                secretKeyRef:
                  name: etf-portfolio-dashboard-api-keys-np
                  key: twelve_data_api_key
          volumeMounts:
            - name: twelve-data-key
              mountPath: /mnt/secrets-store
              readOnly: true
          resources:
            requests:
              cpu: 100m
              memory: 128Mi
            limits:
              cpu: 500m
              memory: 512Mi
          startupProbe:
            httpGet:
              path: /health
              port: http
            periodSeconds: 5
            failureThreshold: 12
          readinessProbe:
            httpGet:
              path: /health
              port: http
            periodSeconds: 10
          livenessProbe:
            httpGet:
              path: /health
              port: http
            periodSeconds: 20
      volumes:
        - name: twelve-data-key
          csi:
            driver: secrets-store.csi.k8s.io
            readOnly: true
            volumeAttributes:
              secretProviderClass: twelve-data
---
apiVersion: v1
kind: Service
metadata:
  name: backend
  namespace: etf-dashboard-np
spec:
  type: ClusterIP
  selector:
    app: backend
  ports:
    - name: http
      port: 8000
      targetPort: http
