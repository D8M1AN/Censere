# Demo: the API (port 8000) and the website (http://localhost:5173) together. Ctrl+C stops both.
demo:
	@test -d web/node_modules || npm --prefix web install
	@trap 'kill 0' INT TERM EXIT; \
	uv run uvicorn api.main:app --port 8000 & \
	npm --prefix web run dev -- --port 5173 --open

run_local_api:
	uvicorn api.main:app --reload

build_image:
	docker build -t ${DOCKER_IMAGE_TAG} .

run_local_container:
	docker run -p 8001:8000 ${DOCKER_IMAGE_TAG}

run_local_container_shell:
	docker run -it ${DOCKER_IMAGE_TAG} bash

auth_docker:
	gcloud auth configure-docker ${GCP_REGION}-docker.pkg.dev

create_docker_repo:
	gcloud artifacts repositories create ${DOCKER_REPO_NAME} \
		--repository-format=docker \
		--location=${GCP_REGION} \
		--description="Repository for storing Docker images"

build_gar_image:
	docker build \
  --platform linux/amd64 \
  -t ${GAR_IMAGE_NAME}:prod .

push_gar_image:
	docker push ${GAR_IMAGE_NAME}:prod

run_gcp_container:
	gcloud run deploy \
  --image ${GAR_IMAGE_NAME}:prod \
  --region ${GCP_REGION}

delete_gcp_service:
	gcloud run services delete \
	${SERVICE} \
	--region ${GCP_REGION}
