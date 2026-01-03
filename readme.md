# Test
1. Generate question about a set of articles from an act in CSV.
2. single chunk content. 
 - verify that a question related to a single article without split can be answer.
3. Multiple chunk answer
4. Generate a question to test the embedding model
5. Test with paid LLM
6. Filter per document: H
7. Add a debug mode in the config
8. Save the retrieved document only in debug mode
9. add an id for the chunks used to answer the question by the LLM 
10. RAGAS evaluation
11. Save and reload the index instead of recreate it each time: H1
12. Extract the source ids to map the the article to enrich the response. The source can be missed, or article cited only. Try to find the best stratgies that cover all the cases.
13. The docker and Cloud run version of cached index.
14. Try sending the full initial chunk to the LLM instead of the embedded chunk. Use the uuid key with the file db_articles_final_X.json. Both db_articles_splitted_final_X.json and db_articles_final_X.json share the same uuid. db_articles_final_X.json contains the initial chunk that is not splitted.

15. Mettre la citattion dans les meta data.

Embedding model


Best LLM for legal tech

https://www.siliconflow.com/articles/en/best-open-source-LLM-for-legal-industry

# Best practices]
- number of document sent to the LLM: 20

conda create --name rules-interpretation python=3.12


# Local conda env
legal-ai2 for python conda env.
To run the local dev server start the python server

```bash
conda activate legal-ai2.
```
To query the endpoint

Use the the query.html file in this folder.
Launch a web server in the folder of the html file:

```bash
npx serve -p 3000
```
Quels sont les status des entreprises?

## Updating the local cache index
This application contains a Qdramt embedded memory server. To make the application startup faster. The cache is build once at the application startup, then cache it for use later.

- **Set the cache folder for a new search engine**
The cache is created at config[vectore_db_cache_dir]. For a new search engine, this value can be changed to avoid conflict with another search engine in the same local machine. The class VectorStoreCacheManager from qdrant_locale_cache use used to load or create a new local cached if necessary.

- **Cache updating**

The cache is upadating automatically when the chuncks file in the config change.






# RUN
This branch is supposed to run in Google Cloud Run with no external data. All the data are stored in the
container at startup in memory.

# Todo list
- reduce the image size (low)
- best practice to reduce cost when running the image in Cloud Run (hight)
- develop the MVP frontend (H)
- Define the best suited use cases (H)
- Experiment with White Label Licensing
- Experiment the tools as lead generation(H)

## Environnment variables
For local dev set the env in etc/bash.bashrc

export OLLAMA_HOST="https://services.demsforall.com/ollama-embedding"
export OLLAMA_BASE_URL="https://services.demsforall.com/ollama-base"

For Dockerfile use them in Dockerfile in the final stage build
ENV OLLAMA_BASE_URL="https://services.demsforall.com/ollama-base" 

## Local Dev mod

For local dev as Qdrant is in memory, use only python app.py with the right confi file

<!-- ## Local Dev mod
- Start Qdrant with the command where qdrant_storage is created:

	sudo docker run -d \
	--name qdrant-container \
	-p 6333:6333 -p 6334:6334 \
	    -v "$(pwd)/qdrant_storage:/qdrant/storage:z" \
	    qdrant/qdrant


- Start the RAG application
* Create a virtual environment with conda
conda create --name rag-qa python=3.12

conda activate rag-qa
pip install -r requirements.txt

python endpoint.py

The RAG application in endpoint.py will use the Qrant docker running.  -->


## Build docker image
- sudo docker build --no-cache -t rag-qa:v1.0.0a .

- run the docker container locally:

sudo docker run -d \
  --name rag-qa-node-container \
  -p 8080:8080 \
  rag-qa:v1.0.0

test inline:
sudo docker run \
  --name rag-qa-node-container \
  -p 8080:8080 \
  rag-qa:v1.0.0a

## Command
- Query








## Run the image in Google Cloud Run (CR)
### Step 1: Authenticate & Configure
- install gcloud
- connect to CR: gcloud auth login
- list the available project: gcloud projects list
- Choose your project: gcloud config set project YOUR_PROJECT_ID

 gcloud config set project project-dev-466105

- Choose a region (for example, europe-west1)

gcloud config set run/region europe-west1



### Step 2: Enable Required Services

gcloud services enable run.googleapis.com # to enable Cloud RUN
gcloud services enable artifactregistry.googleapis.com 

To enable Artifact R


### Step 3: Tag and Push the Docker Image to Artifact Registry

A. Create an Artifact Repository (only once):

gcloud artifacts repositories create all-images \
  --repository-format=docker \
  --location=europe-west1

B. Tag your image:

docker tag my-app:latest europe-west1-docker.pkg.dev/YOUR_PROJECT_ID/my-repo/my-app

example: project-dev-466105

sudo docker tag rag-qa:v1.0.0a europe-west1-docker.pkg.dev/project-dev-466105/all-images/rag-qa:v1.0.0a


C. Authenticate Docker with Google:

Give the current user Docker access: sudo usermod -aG docker $USER
Then log out and log back in, or run: newgrp docker
Then run:

gcloud auth configure-docker europe-west1-docker.pkg.dev



D. Push your image:

docker push europe-west1-docker.pkg.dev/YOUR_PROJECT_ID/my-repo/my-app

Example:
docker push europe-west1-docker.pkg.dev/project-dev-466105/all-images/rag-qa:v1.0.0a

### Step 4: Deploy to Cloud Run

gcloud run deploy rag-qa \
  --image=europe-west1-docker.pkg.dev/project-dev-466105/all-images/rag-qa:v1.0.0a \
  --platform=managed \
  --region=europe-west1 \
  --allow-unauthenticated \
  --cpu=4 \
  --timeout=3600 \
  --max-instances=3 \
  --memory=10Gi


Delete the deployed image from Artifact Registry

gcloud artifacts docker images delete \
  europe-west1-docker.pkg.dev/project-dev-466105/all-images/rag-qa:v1.0.0 \
  --delete-tags \
  --quiet



Service URL: https://rag-qa-817566027581.europe-west1.run.app

curl -X POST https://rag-qa-817566027581.europe-west1.run.app/query   -H "Content-Type: application/json"   -d '{"query": "Quelles mentions sont obligatoires dans les statuts d une société ?", "model": "llama3.1:8b", "provider": "ollama"}' | jq



---
# Health check
curl http://localhost:8080/health

# RAG query
curl -X POST http://localhost:8080/query \
  -H "Content-Type: application/json" \
  -d '{"query": "Quelles mentions sont obligatoires dans les statuts d une société ?", "model": "llama3.1:8b", "provider": "ollama"}' | jq


curl -X POST http://localhost:8080/query \
  -H "Content-Type: application/json" \
  -d '{"query": "Article: Art. 14., Livre Ier.: Du commerce en général, TITRE II.: Des livres de commerce (L. 19 décembre 2002)", "model": "gpt-oss:20b", "provider": "ollama"}' | jq


curl -X POST http://localhost:8080/query \
  -H "Content-Type: application/json" \
  -d '{"query": "Quels sont les pouvoirs exerces par les représentants de la masse des obligataires?", "model": "gpt:oss:20b", "provider": "ollama"}' | jq


   


curl -X POST http://localhost:8080/query \
  -H "Content-Type: application/json" \
  -d '{"query": "Quels sont les artiles qui parlent de la fixation des critères de présentation et de forme des documents destinés à la publication au Recueil électronique des sociétés et associations", "model": "llama3.1:8b", "provider": "ollama"}' | jq





Quels sont les artiles qui parlent de la fixation des critères de présentation et de forme des documents destinés à la publication au Recueil électronique des sociétés et associations

