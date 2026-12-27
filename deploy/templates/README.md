# Modelos de implantação

Estes modelos não criam um ambiente. Forneça os valores reais fora do Git
e use um contexto Kubernetes explícito. Os exemplos validam as alterações
no servidor sem aplicá-las. Requisitos: shell POSIX, envsubst e kubectl.

## Imagem

Para cada Deployment existente, informe os nomes dos contêineres e a imagem
da versão aprovada, fixada por digest. O patch estratégico preserva os
demais campos. Confira os nomes: um nome inexistente pode adicionar um
contêiner, em vez de atualizar o existente.

```sh
(
  set -eu
  : "${CONTEXT:?}" "${NAMESPACE:?}" "${DEPLOYMENT:?}"
  : "${INIT_CONTAINER:?}" "${APP_CONTAINER:?}" "${IMAGE_REF:?}"
  export INIT_CONTAINER APP_CONTAINER IMAGE_REF
  envsubst '$INIT_CONTAINER $APP_CONTAINER $IMAGE_REF' < deploy/templates/image.patch.yaml.in |
    kubectl --context "$CONTEXT" -n "$NAMESPACE" patch deployment "$DEPLOYMENT" \
      --type=strategic --patch-file /dev/stdin --dry-run=server -o yaml
)
```

## NodePort e política de entrada

Informe a porta existente do Service, a porta numérica do contêiner e a
porta reservada para o NodePort. Use um seletor específico do painel e um
CIDR restrito à origem autorizada, conforme vista pelo nó. Em caso de NAT
compartilhado, todos os clientes desse NAT poderão alcançar o login.
Mantenha as políticas de isolamento do namespace: regras de permissão de
NetworkPolicy são aditivas.

```sh
(
  set -eu
  : "${CONTEXT:?}" "${NAMESPACE:?}" "${SERVICE:?}" "${POLICY_NAME:?}"
  : "${LABEL_KEY:?}" "${LABEL_VALUE:?}" "${SOURCE_CIDR:?}"
  : "${SERVICE_PORT:?}" "${TARGET_PORT:?}" "${NODE_PORT:?}"
  export NAMESPACE POLICY_NAME LABEL_KEY LABEL_VALUE SOURCE_CIDR
  export SERVICE_PORT TARGET_PORT NODE_PORT
  envsubst '$POLICY_NAME $NAMESPACE $LABEL_KEY $LABEL_VALUE $SOURCE_CIDR $TARGET_PORT' \
    < deploy/templates/ingress.yaml.in |
    kubectl --context "$CONTEXT" -n "$NAMESPACE" apply -f - --dry-run=server -o yaml
  envsubst '$SERVICE_PORT $TARGET_PORT $NODE_PORT' < deploy/templates/service.patch.yaml.in |
    kubectl --context "$CONTEXT" -n "$NAMESPACE" patch service "$SERVICE" \
      --type=strategic --patch-file /dev/stdin --dry-run=server -o yaml
)
```

Para aplicar, revise as saídas e repita sem `--dry-run=server`: primeiro
a política e depois o Service. Com `externalTrafficPolicy: Local`, teste
pelo endereço de um nó com endpoint local pronto. O Service não fornece TLS.
