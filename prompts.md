

## Web page v2

Suppose I have the following HTML code. I want to add a dropdown list for the variable top_k. Currently it default to 10. 
Can you rewrite the following HTML code so that I can have a dropdown select list with the following option 5, 10, 15 or 20. It will be also possible to type arbitrary integer value. Do not change the style.

```html
<body>
    <div class="container">
        <div class="header">
            <h1>Recherche Juridique</h1>
            <p>Interrogez la base de données des documents juridiques</p>
        </div>

        <div class="query-card">
            <form id="queryForm">
                <div class="form-group">
                    <label for="query">Votre question</label>
                    <textarea 
                        id="query" 
                        name="query" 
                        class="query-input" 
                        placeholder="Exemple: Quels sont les articles qui parlent de la fixation des critères de présentation..."
                        required
                    ></textarea>
                </div>

                <div class="form-row" style="display: none;">
                    <div class="form-group">
                        <label for="model">Modèle</label>
                        <select id="model" name="model" class="select-input">
                            <option value="llama3.1:8b">Llama 3.1:8b</option>
                            <option value="llama3.2">Llama 3.2</option>
                            <option value="mixtral">Mixtral</option>
                        </select>
                    </div>

                    <div class="form-group">
                        <label for="provider">Fournisseur</label>
                        <select id="provider" name="provider" class="select-input">
                            <option value="ollama">Ollama</option>
                            <option value="openai">OpenAI</option>
                            <option value="anthropic">Anthropic</option>
                        </select>
                    </div>
                </div>

                <button type="submit" class="search-button" id="searchBtn">
                    <span class="button-text">Rechercher</span>
                    <div class="loading" id="loading"></div>
                </button>
            </form>
        </div>

        <div class="result-card" id="resultCard">
            <div class="result-header">
                <h2>Résultats de la recherche</h2>
            </div>
            <div class="result-content" id="resultContent">
            </div>
        </div>
    </div>

    <script>
        const form = document.getElementById('queryForm');
        const resultCard = document.getElementById('resultCard');
        const resultContent = document.getElementById('resultContent');
        const searchBtn = document.getElementById('searchBtn');
        const loading = document.getElementById('loading');
        const buttonText = document.querySelector('.button-text');

        // Convert markdown-style newlines to HTML breaks
        function convertMarkdownToHtml(text) {
            return text
                .replace(/\\n/g, '<br>')
                .replace(/\n/g, '<br>')
                .replace(/\*\*(.*?)\*\*/g, '<strong>$1</strong>')
                .replace(/\*(.*?)\*/g, '<em>$1</em>')
                .replace(/`(.*?)`/g, '<code>$1</code>')
                .replace(/^### (.*$)/gm, '<h3>$1</h3>')
                .replace(/^## (.*$)/gm, '<h2>$1</h2>')
                .replace(/^# (.*$)/gm, '<h1>$1</h1>');
        }

        form.addEventListener('submit', async (e) => {
            e.preventDefault();
            
            // Show loading state
            searchBtn.disabled = true;
            loading.style.display = 'block';
            buttonText.textContent = 'Recherche en cours...';
            resultCard.style.display = 'none';
            
            // Clear previous error messages
            const existingError = document.querySelector('.error-message');
            if (existingError) {
                existingError.remove();
            }

            const formData = new FormData(form);
            const queryData = {
                query: formData.get('query'),
                model: formData.get('model'),
                provider: formData.get('provider'),
                top_k: 10
            };

            try {
                const response = await fetch('http://localhost:8080/query', {
                    method: 'POST',
                    headers: {
                        'Content-Type': 'application/json',
                    },
                    body: JSON.stringify(queryData)
                });

                if (!response.ok) {
                    throw new Error(`HTTP error! status: ${response.status}`);
                }

                const result = await response.json();
                
                // Extract the response value from the JSON object
                const responseText = result.response || result;
                const formattedResult = convertMarkdownToHtml(responseText);
                
                // Show success indicator
                const successDiv = document.createElement('div');
                successDiv.className = 'success-indicator';
                successDiv.textContent = 'Recherche terminée avec succès!';
                resultContent.innerHTML = '';
                resultContent.appendChild(successDiv);
                
                // Add the formatted result
                const contentDiv = document.createElement('div');
                contentDiv.innerHTML = formattedResult;
                resultContent.appendChild(contentDiv);
                
                // Show result card
                resultCard.style.display = 'block';
                resultCard.scrollIntoView({ behavior: 'smooth' });

            } catch (error) {
                console.error('Error:', error);
                
                // Show error message
                const errorDiv = document.createElement('div');
                errorDiv.className = 'error-message';
                errorDiv.innerHTML = `
                    <strong>Erreur lors de la recherche:</strong><br>
                    ${error.message}<br>
                    <small>Vérifiez que le serveur est en marche sur http://localhost:8080</small>
                `;
                
                form.appendChild(errorDiv);
            } finally {
                // Reset button state
                searchBtn.disabled = false;
                loading.style.display = 'none';
                buttonText.textContent = 'Rechercher';
            }
        });

        // Auto-resize textarea
        const textarea = document.getElementById('query');
        textarea.addEventListener('input', function() {
            this.style.height = 'auto';
            this.style.height = this.scrollHeight + 'px';
        });
    </script>
</body>
```

## Web page v1

Can you write a minimalist and visually appealing web page using JavaScript, HTML, and CSS to query a REST API?

Currently, I use this `curl` command:

```bash
curl -X POST http://localhost:8080/query \
  -H "Content-Type: application/json" \
  -d '{"query": "Quels sont les articles qui parlent de la fixation des critères de présentation et de forme des documents destinés à la publication au Recueil électronique des sociétés et associations", "model": "llama3.1:8b", "provider": "ollama"}'
```

Requirements:

1. The result returned by the API is in Markdown format and may contain newline characters like `\n`. These must be rendered as `<br>` in HTML.
2. The page should contain all necessary UI elements to enter the query, send it to the API, and display the response.
3. The API response is a JSON object like:

```json
{
  "response": "string"
}
```

Only display the `response` value to the user (do not show the full JSON).
4\. The design must be minimalist and simple, with a neutral background and clean typography.

Run the server to open the web page: npx serve -p 3000


