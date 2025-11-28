# Dex Log Resolver Microservice

FastAPI wrapper around `EthResolveLogService` that exposes REST endpoints to parse logs, resolve trades, and resolve pools. It expects the same payload shapes as the existing dataclasses.

## Endpoints
- `POST /api/parse-log` — body `{ "log": <EthReceiptLog>, "filterForEvents": ["Swap"], "chainId": 1?, "rpcUrl": "..."? }`, returns parsed log or `null`.
- `POST /api/resolve-log` — body `{ "parsedLog": <ParsedReceiptLog>, "dexPool": <EthDexPool>, "tokensForPool": [<EthToken>], "transfersForTransaction": [<EthTokenTransfer>], "chainId": 1?, "rpcUrl": "..."? }`, returns `EthDexTrade` or `null`.
- `POST /api/resolve-asset` — body `{ "parsedLog": <ParsedReceiptLog>, "chainId": 1?, "rpcUrl": "..."? }`, returns `EthDexPool` or `null`.
- `GET /health` — health probe.

## Running locally
```bash
export ETH_RPC_URL=https://your-default-rpc     # used when chainId/rpcUrl not provided in request
# export CHAIN_ID=1                             # optional default chain
uvicorn microservices.log_resolver_service.app.main:app --reload
```

## Docker
```bash
docker compose -f microservices/log_resolver_service/docker-compose.yml up --build
```

## Helm
```bash
helm upgrade --install log-resolver microservices/log_resolver_service/helm/log-resolver \
  --set env.ETH_RPC_URL=https://your-rpc \
  --set env.CHAIN_ID=1
```
