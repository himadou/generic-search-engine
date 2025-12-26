
## Task 1: 
Suppose I have a huge list of dictionaries that I want to access for each API call in the server side. Each dictionary in the list has a unique `metadata.chunk_id`. `chunk_id` is a nested key inside the key `metadata`.

Write a python function that create a dictionary based on the list to optimize the access,  as follow:
- the function will receive as input the path to the file containing the list of the json list.
- build the dictionary with key the `chunk_id` for each list
- return the new dictionary 



## Task 2: Extract reference from the LLM response and clean the response

Suppose I have an LLM response that list the reference sources used to answwer the user question. Here is an extract of the answer from the LLM. The sources are referenced at the bottom of the response. Here, in the below example the source is `Sources : [cc20231101-55]`. It can be a markdown like this `**Sources** : [cc20231101-55]`. The list can have also many references like `Sources : [cc20231101-55, cc20231101-45, cc20231101-37]`. Here the are 3 elements in the list. The format of the reference can change.

Example of the LLM respose:

```
Ainsi, la dépossession du débiteur à l’égard des tiers se matérialise par la notification/acceptation du gage (acte authentique ou sous seing privé) et la preuve de cette formalité.  

Sources : [cc20231101-55]
```
For this example above the returned text without the references will be:
```
Ainsi, la dépossession du débiteur à l’égard des tiers se matérialise par la notification/acceptation du gage (acte authentique ou sous seing privé) et la preuve de cette formalité. 
```
and the python list will be `[cc20231101-55]`.


Can you write a **robust python function** that do the following:
- receive the the llm response that is a string, 
- extract the reference list as a python list
- Remove the referemces from the original text. 
- return the input text without the reference at the bottom, and the extracted references as python list.
- the function will called 

## Generate references

Suppose I have the following data:
- A dictionary called CHUNK_DB that contains chunks for RAG documents. Each chunk has the following structure:

```json
  {
    "page_content": "## Article: Art. 2., Livre Ier.: Du commerce en général, TITRE Ier.: Des commerçants, Acte: Code de commerce\n\nLes lettres de change, mandats, billets ou autres effets à ordre ou au porteur; Toutes obligations de commerçants, qu'elles aient pour objet des immeubles ou des meubles, à moins qu'il ne soit prouvé qu'elles aient une cause étrangère au commerce.",
    "metadata": {
      "metadata": {
        "article": {
          "id": "art_2",
          "num": "Art. 2."
        },
        "book": {
          "num": "Livre Ier.",
          "heading": "Du commerce en général"
        },
        "title": {
          "num": "TITRE Ier.",
          "heading": "Des commerçants"
        }
      },
      "hierarchy": [
        "article",
        "book",
        "title"
      ],
      "act": {
        "name": "Code de commerce",
        "dateApplicability": "2023-11-01",
        "publicationDate": "2016-01-01",
        "type": "code",
        "country": "Luxembourg"
      },
      "link": "https://legilux.public.lu/eli/etat/leg/code/commerce/20231101#art_2",
      "keywords": [],
      "references": [
        {
          "reference_text": "L. 21 juillet 1992",
          "link": "https://legilux.public.lu/eli/etat/leg/loi/1992/07/21/n1/jo"
        }
      ],
      "dateApplicability": "2015-08-01",
      "uuid": "16d7226b-0b9c-4af2-b2a2-e4ddc6ba2363",
      "chunking": {
        "token_count": 71,
        "is_single_chunk": false,
        "chunk_rank": 2
      },
      "start_index": 2,
      "doc_id": "cc20231101",
      "chunk_id": "cc20231101-3"
    }
  }
```
The chunks has a structure of langChain documents. For each element of CHUNK_DB, the key `metadata.chunk_id` for `CHUNK_DB[metadata.chunk_id]` will give the chunk.

- I also have a list that corresponds to chunk keys. This list is called cited_chunk_keys. You can give it a better name if possible. This list is the referenced chunks used to answer a RAG question by LLM in the generation step. So I want to add to the LLM response the list of articles used to respond and the articles cross referenced in the article used. Each chunk corresponds to a legal article. I want to generate 2 sections of text that will be appended to the llm response. Find a better name in French for each section


### Citations

For each element in cited_chunk_keys, find the corresponding chunk in CHUNK_DB and generate a citation that follows this template in markdown. Make sure the citations are clearly easy to read.

```markdown
**Article: {{metadata.metadata.article.num}}, {{metadata.act.name}} ({{metadata.act.country}})** — • [Lien web]({{metadata.link}})
```
- metadata.metadata.article.num is the article number chunk in json format
- metadata.act.name is the act bame
- metadata.act.country is the country
- metadata.link is the web url


### Références croisées

The second section of the generated narkdown will be to list references inside the chunk `metadata.references`. This list can be empty.

```markdown
- [{{ metadata.references.reference_text }}]({{ metadata.references..link }})
```

You can use Jinja if necessary.

The function will do the following:
- receive as input the cited_chunk_keys.
- Use the elements in cited_chunk_keys to find the chunks in CHUNK_DB, then generate the 2 section Citattions and "Références croisées".






-
**Art. {{article_num}}, {{act_name}} ({{country}})** — [ELI]({{eli}}) • [Lien web]({{web_link}})

Suppose I have the following cross reference in an article:

      "references": [
        {
          "reference_text": "L. 21 juillet 1992",
          "link": "https://legilux.public.lu/eli/etat/leg/loi/1992/07/21/n1/jo"
        }
      ]

How to list these cross reference bellow the LLM response?