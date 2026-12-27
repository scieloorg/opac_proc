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
