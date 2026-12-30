These are parts of a research paper, cut into numbered passages. For each question below, judge each listed passage on its own:
does a complete answer to the question need it? Say yes if the answer would lose something without it. Say no if it only repeats
the topic's words or is only loosely related. The other passages are shown as context only.

- purpose: What is the purpose of this study?
  passages to judge: 4, 15, 20
- methods: How was the study carried out (design, data or participants, what was compared, analysis)?
  passages to judge: 11, 21, 22, 23, 24, 28, 43, 44, 45, 50
- results: What are the main findings?
  passages to judge: 29
- limitations: What are the limitations of the study?
  passages to judge: 20, 23, 27

Write only this JSON to the output file, with every listed passage once: {"<question name>": {"<passage number>": true or false, ...}, ...}

# Passages

## Introduction

[2] The rapid advancement of Large Language Models (LLMs) has significantly transformed various industries and applications (Hadi et al. 2023), revolutionizing tasks such as text generation, summarization, question-answering systems, and chatbots (Dam et al. 2024; Kumar et al. 2023). These sophisticated models have demonstrated remarkable proficiency in understanding and generating human-like text, leading to widespread adoption in multiple sectors (Hadi et al. 2023). Recent developments in neural architectures and training methodologies (Vaswani et al. 2017; Brown et al. 2020; Liu et al. 2019; Raffel et al. 2020; Xu et al. 2022) have enabled these models to process and generate increasingly complex and contextually relevant responses. However, as LLMs become integral to critical applications, the need for accurate information retrieval and response generation has intensified (Bender et al. 2021; van Schaik and Pugh 2024). This evolution has prompted a shift
^*These authors contributed equally.
Copyright © 2025, Association for the Advancement of Artificial Intelligence (www.aaai.org). All rights reserved.

[3] from standalone LLM responses to hybrid systems that integrate external knowledge sources, aiming to improve the factual accuracy and relevance of generated content (Es et al. 2023; Zhao et al. 2024a).

[4] Retrieval Augmented Generation (RAG) systems have emerged as a prominent solution, combining LLMs with external databases to ground responses in factual information (Lewis et al. 2020). This approach mitigates issues like hallucinations (instances where models generate plausible but incorrect information) by providing access to up-to-date and domain-specific data. While RAG systems have proven effective, they face challenges in integrating retrieval mechanisms and maintaining knowledge bases. In response, tool-augmented LLM agents have been developed, using search engines and APIs to retrieve information dynamically, offering greater flexibility, particularly when knowledge requires frequent updates (Qu et al. 2024). Despite these advancements, systematic comparisons between RAG and tool-augmented approaches remain limited. Comprehensive benchmarking metrics assessing retrieval accuracy, response quality, latency, and maintenance overhead are essential for understanding their relative trade-offs and guiding the development of efficient, reliable LLM-based systems tailored to specific applications (Gao et al. 2023b; Es et al. 2023).

[5] This study aims to address this gap by conducting a comparison of traditional RAG systems vs. tool-augmented LLM agents. By systematically comparing their retrieval mechanisms and response quality, we seek to provide insights into their respective strengths and limitations. First, we cover a review of related work in the field of LLM-based retrieval systems and their applications. We then detail our methodology, which encompasses the implementation of RAG systems, tool-augmented LLM agentic frameworks, and our approach to evaluation using LLM-as-a-Judge. We then describe the datasets used in this study and our experimental setup. Finally we show how agentic systems without a standing vector database can perform competitively with traditional RAG approaches.

## Related Work

[9] The emergence of tool-augmented approaches has demonstrated significant effectiveness in handling complex queries that require current information, representing a notable advancement in LLM capabilities (Xu et al. 2023; Wu et al. 2024). These systems can dynamically select and utilize appropriate tools based on the query context, offering advantages in maintenance requirements compared to traditional retrieval-augmented implementations (Mialon et al. 2023). The reduced need for maintaining extensive vector databases makes tool-augmented LLMs particularly attractive for resource-constrained applications, while their ability to execute real-time searches ensures accuracy in time-sensitive contexts. Furthermore, tool-augmented LLMs demonstrate enhanced adaptability to new scenarios and use cases, as they can leverage existing tools and APIs without requiring extensive retraining or knowledge base updates (Mialon et al. 2023). This flexibility, combined with their ability to chain multiple tools together for complex reasoning tasks, positions tool-augmented LLMs as a promising direction for developing more versatile and maintainable AI systems (Chen et al. 2024b).

[10] The comparative analysis of RAG and tool-augmented LLM approaches reveals significant gaps in systematic evaluation methodologies, particularly in standardized benchmarking datasets that reflect real-world document formats and retrieval scenarios. While both approaches demonstrate distinct advantages, the absence of comprehensive datasets that include varied document formats (PDFs, web pages, structured databases) hampers robust comparison (Joshi et al. 2017; Kwiatkowski et al. 2019; Pang et al. 2022; Yang et al. 2018). Current benchmarking efforts focus on retrieval accuracy, response quality, latency, and maintenance costs, but often fail to account for the practical challenges of handling diverse document types and formats (Chen et al. 2024a; Gao et al. 2023a). This limitation is particularly notable in evaluating tool-augmented approaches that utilize document processing tools, where standardized testing frameworks are largely absent (Yuan et al. 2024).

[11] Effective comparison requires multiple evaluation criteria, including retrieval precision, response accuracy, and user satisfaction, especially in user-facing applications where interaction quality and retrieval depth significantly impact system performance.

[12] Operational considerations further highlight the distinct trade-offs between these approaches. RAG systems typically demand substantial resources for maintaining and updating knowledge bases, particularly challenging in rapidly evolving domains where frequent updates are necessary (Guu et al. 2020; Fan et al. 2024). While tool-augmented LLM agents potentially reduce maintenance overhead by leveraging existing external tools, they introduce dependencies on external services and may face reliability issues when these services are unavailable (Mialon et al. 2023). Vector database maintenance in RAG systems often incurs higher infrastructure costs, especially for organizations requiring frequent data updates (Fan et al. 2024). However, tool-augmented LLM approaches may encounter latency issues and operational risks due to external dependencies (Qu et al. 2024). These trade-offs become particularly crucial in applications where system adaptability and responsiveness are priorities, requiring careful consideration of resource management strategies and reliability requirements .

[13] The choice between RAG and tool-augmented approaches ultimately depends on specific use case requirements, available resources, and the balance between maintenance overhead and system reliability.

## Methodology > Datasets

[15] To comprehensively compare traditional vector-based RAG approaches with our proposed agentic search methodology, we curated a diverse corpus of documents that vary in technical complexity, domain specificity, and linguistic structure. These datasets, sourced from llamahub (Llamahub), were selected as they represent standard RAG benchmarks and ensure reproducibility of our experiments. The datasets include the source pdf, along with questions and associated reference context and answers. The selected datasets represent some of the different challenges commonly encountered in real-world RAG applications:
PaulGrahamEssay: The complete essays from Paul Graham’s personal blog, selected for their complex argumentative structure and interdisciplinary nature (Kamradt 2023).
Llama2: The technical paper describing Meta’s Llama 2 language model architecture and training methodology (Touvron et al. 2023).
HistoryOfAlexnet: Covers the development and impact of the AlexNet convolutional neural network (Alom et al. 2018).
BlockchainSolana: Technical documentation and whitepapers related to the Solana blockchain platform (Li et al. 2021).

[16] LLM: A comprehensive survey paper on Large Language Models (Guo et al. 2023).
FinanceBench: A benchmark covering multiple publicly-traded company’s public filings released between 2015 and 2023, including 10Ks, 10Qs, 8Ks, and Earnings Reports (Islam et al. 2023).

## Methodology > Evaluation Methodology

[20] To compare the baseline RAG approach with the keyword-search agent, the RAGAS evaluation framework Es et al. (2023) was used. This provides a suite of traditional and LLM-as-a-judge based metrics. The primary metrics evaluated include:
Faithfulness which measures factual consistency between the generated answer and the contexts used by the LLM to support its answer.
Context Recall which measures the extent to which all the chunks relevant to answering a query are retrieved.
Answer Correctness which measures the factual accuracy of the generated answer to the ground truth answer.
To assess variance in the agentic approach, metrics were calculated over multiple runs. For the FinanceBench dataset only answer correctness was evaluated and compared for the baseline RAG and agentic approaches due to the complexity of the tables and other complex structures present that poses a challenge for context-chunk based evaluation metrics.

## Results

[21] The comparative analysis between the keyword search agent and baseline RAG approaches revealed interesting patterns across three key metrics: faithfulness, context recall, and answer correctness as detailed in Table 1. The agent’s performance relative to RAG was evaluated using attainment scores, which represent the percentage achievement of the agent compared to the RAG baseline. In terms of faithfulness, the agent demonstrated strong performance, achieving an average attainment score of 94.52% across all datasets. The agent performed particularly well on the LLM Survey paper dataset, reaching 99.26% of RAG’s performance, while showing slightly lower but still substantial attainment (88.45%) on the Llama2Paper dataset. Context recall metrics showed more variability, with an average attainment score of 88.05%. The agent achieved near-parity with RAG on the BlockchainSolana and LLM Survey paper datasets (99.62% and 98.71% attainment, respectively), though performance was notably lower for the Llama2Paper dataset (70.56% attainment). For answer correctness, the agent maintained strong performance with an average attainment of 91.48%.

[22] Particularly noteworthy were the results on the BlockchainSolana and LLM Survey paper datasets, where the agent achieved virtual parity with RAG (99.97% and 99.51% attainment, respectively). The lowest attainment in this category was observed in the PaulGrahamEssay dataset (79.91%). For a coverage comparison of both approaches on all three metrics, see Figure 2.

[23] Overall, these results suggest that while the keyword search agent generally performed slightly below the RAG baseline, it maintained competitive performance levels, consistently achieving above 88% average attainment across all three metrics without the use of any semantic search via a vector database. We specifically highlight the performance in the BlockchainSolana dataset where context recall and answer correctness are over 99% of the baseline. This indicates that the agent-based approach could serve as a viable alternative to traditional RAG systems, particularly in scenarios where computational efficiency is desired or where vector-database usage is not optimal. Like all retrieval approaches, we observe performance variance across datasets and content types. For example, the PaulGrahamEssay dataset that is characterized by its interdisciplinary writing style, had lower attainment scores and underscores the importance of continued research into improving contextual comprehension beyond keyword matching.

[24] For the complex documents in the FinanceBench dataset, the results show consistent improvement over the traditional RAG baseline, with an average improvement of approximately 6 percentage points. The agent-based approach achieved a mean correctness score of 30.40% (σ = 1.31), compared to 24.24% for the traditional RAG system as detailed in Table 2. This improvement suggests that our agent’s ability to actively search and interact with complex documents through commands provides more effective information retrieval compared to static chunk-based retrieval methods. The consistency across multiple runs also indicates the stability of our approach.

[25] Table 1: Comparison of Agent vs RAG metrics across different datasets, including Attainment Scores (%). Averages are shown  |  | Faithfulness | Context Recall | Answer Correctness Dataset Name | Agent | RAG Attain. (%) | Agent RAG Attain. (%) | Agent RAG Attain. (%) PaulGrahamEssay | 0.8662 | 0.9056 95.65 | 0.7527 0.8583 87.70 | 0.5808 0.7268 79.91 Llama2Paper | 0.7252 | 0.8199 88.45 | 0.6148 0.8713 70.56 | 0.5823 0.6661 87.42 HistoryOfAlexnet | 0.7280 | 0.7657 95.08 | 0.6968 0.8330 83.65 | 0.6406 0.7073 90.57 BlockchainSolana | 0.8122 | 0.8627 94.15 | 0.7422 0.7450 99.62 | 0.5870 0.5872 99.97 LLM Survey paper | 0.8061 | 0.8121 99.26 | 0.6355 0.6438 98.71 | 0.5123 0.5148 99.51 Average |  | 94.52 % | 88.05 % | 91.48 %
in the final row.
Table 2: Comparison of Agent vs RAG answer correctness (%) across a subset of the FinanceBench dataset. ^∗Run 4 removed Johnson & Johnson reports from the dataset as the reference files were made unavailable publicly midexperimentation. System Configuration | Answer Correctness (%) Traditional RAG Agent (3 run Average) | 24.24 32.71 Agent (Run 4)^∗ | 39.64

## Results > Agentic keyword search vs. Claude computer use

[26] Due to the recent popularity of Computer Use capabilities introduced via beta features in Anthropic Claude Sonnet 3.5 v2 model (Anthropic 2024) and more recently with OpenAI’s operator (OpenAI 2025), we compared our method with this new capability that allows direct interaction with computer systems through shell commands and file operations, also offering a way to analyze documents and retrieve information without relying on vector databases (Hu et al. 2024a; Lala ´ et al. 2023). By using the Anthropic Claude Sonnet 3.5 v2 model, we created an agent that follows a structured workflow to answer questions based on access to the raw PDF datasets.

[27] We observe that the agent typically first opens the PDF in Firefox browser, uses keyboard shortcuts (ctrl + F) for precise term location, and captures screenshots of the relevant content before answering. We tested the Computer Use agent on seven representative questions from the FinanceBench dataset.(Islam et al. 2023) and manually evaluated results . The agent consistently produced accurate and comprehensive answers. However, the approach faces certain operational challenges, common with our original agent, including occasional failures between API calls. Side-byside comparisons of our agent and computer use showed effectively similar results (see appendix), though we highlight that our agent approach is far simpler to set up and reproduce.

## Conclusion

[28] Our study demonstrated that agentic keyword search approaches can achieve comparable performance to traditional vector database RAG systems in document-based question answering tasks. Our experiments across diverse datasets showed that tool-augmented LLM agents using simple keyword search tools can attain over 90% of the performance metrics of vector-based RAG implementations without the need for maintaining standing vector databases. By leveraging existing command-line tools and LLM reasoning capabilities, this method provides a robust alternative to traditional RAG systems, particularly in scenarios where information evolves rapidly or where resource constraints limit the feasibility of maintaining extensive vector databases. However, several limitations were identified, including performance degradation with large documents, restricted multimedia handling, and context window constraints. The keyword search approach shows limitations in capturing contextual nuances, although partially mitigated through iterative refinement and the agent’s inherent semantic reasoning capabilities.

[29] The current implementation also struggles with ambiguous queries and lacks long-term knowledge retention. Furthermore, privacy protections and ethical implications of automated retrieval systems require further investigation, including the implementation of appropriate guardrails such as data access controls and content filtering. Future research will focus on developing more automated, generalizable search strategies that can be useful across document types.

## Appendix > Agent terminal tool instructions

[42] 35 ***********
We use the standard zero shot agent template from langchain
36 - If a complex query fails, try a series
but provide a detailed description of the following tools it
of simpler queries instead.
37 - ALWAYS try to return larger context
can use via the terminal:
with -C 5 with both rga and pdfgrep
1 terminal: Run shell commands on this
to get 2 or more lines around the
Linux machine to search
information in the "files/"
returned keyword match.
folder. The commands to use are:
38 - remember that you MUST do ’sh
2 pdfmetadata.sh’ first to understand 3 what files you are dealing with and 4 ‘‘‘pdfmetadata.sh‘‘‘
then continue your search.
5 --------------------
39 - your action should always just be "
6 YOU MUST first print details of pdf
terminal" and action input is the files in the files/ folder (ALWAYS
full command you want to run in the start with this without any changes)
terminal
7 # sh pdfmetadata.sh
40 ***********
8
9 This gives you file level metadata that
Example detailed agent run
is useful to narrow down the search.
The table 3 below shows a partial run of how our agent plans
Then use rga or pdfgrep. Action input
and executes commands to reach the final answer. The en-

[43] must start with rga or pdfgrep and
tire run can be seen in our supplementary material section
contain the full command.:
of our associated github repository.^1 For easier readability,
10
commands run in the terminal corresponding to the origi-
11 ‘‘‘rga‘‘‘
nal user question are shown in blue. The agent first uses the
12 ---------
13 A command line tool to search through
‘pdfmetadata’ shell script to discover details about files ex-
files via keyword searches and regex
isting in a local folder. Then, it uses ‘rga‘ to look for content
patterns. All files relvent to this
related to Hyperledgerfabric. Then, it dives deeper into spe-
task are in the files/ folder.
cific pages using the ‘pdfgrep’ command to finally get the
14
context required for the final answer.
15 - To find a search term in specific file
(use regex pattern)
16 rga ’searchterm\w*’ ./files/filename.pdf 17
18 - To search with multiple keyword matches across multiple files: 19 rga ’keyword1|keyword2|keyword3’ ./files
/
20
21 - Use -i for case insensitive search.
22
23
24 ‘‘‘pdfgrep‘‘‘
25 -------------
26 Another commandline tool specifically
for search with PDFs. Useful for
^1 https://github.com/amazon-science/aws-research-special cases when:

[44] science/tree/main/ShellAgent

## Appendix > Computer Use Agent Interactions

[45] Table 4 below shows example responses from our agent to various questions about American Express’s 2022 financial statements, including the context used to derive each answer. These examples demonstrate our Computer Use agent’s capabilities, which employs command-line tools and direct file operations to extract and verify information from PDF documents without relying on vector databases.
Question
Which debt securities are registered to trade on a national securities exchange under American Express’ name as of 2022?
Output
As of 2022, American Express has only

[46] Table  |  | its Common Shares (par value $0.20 per Step | Agent observation | share) registered under Section 12(b) of the Question | What are the three main components in | Securities Exchange Act to trade on the  | Hyperledger Fabric and what role does each component play in the system? | New York Stock Exchange under the sym-bol ’AXP’. No debt securities are regis- Action input | sh pdfmetadata.sh | tered to trade on any national securities ex- Observation | -e File Title Author Subject Keywords | change. | Creator Producer CreationDate ModDate Context | The company explicitly states under ’Secu-  | Tagged Pages Encrypted PageSize FileSize | rities registered pursuant to Section 12(b)  | Optimized PDFVersion ./files/Blockchain- | of the Act’ only its common shares. | Solana.pdf Markus Richter ... | While American Express has signifi- Thought | The pdfmetadata output does not seem to contain information directly relevant to the main components of Hyperledger Fabric. I | cant debt securities outstanding, these are not exchange-listed. The company main-tains debt ratings from major agencies

[47] Table (continued)
 |  | its Common Shares (par value $0.20 per
| should search through the PDF files using the rga or pdfgrep tools to look for con-tent related to ”Hyperledger Fabric com-ponents”, ”Fabric architecture”, or similar phrases. | (Moody’s, S&P, and Fitch) for its unse-cured debt programs. Their debt securi-ties are primarily issued through private/in-stitutional channels rather than listed ex-changes.

[48] Table contain information directly relevant to the |  | not exchange-listed. The company main- main components of Hyperledger Fabric. I |  | tains debt ratings from major agencies should search through the PDF files using |  | (Moody’s, S&P, and Fitch) for its unse- the rga or pdfgrep tools to look for con- |  | cured debt programs. Their debt securi- tent related to ”Hyperledger Fabric com- |  | ties are primarily issued through private/in- ponents”, ”Fabric architecture”, or similar |  | stitutional channels rather than listed ex- phrases. |  | changes. Action input rga -i ’hyperledger fabric | Question | What are the geographies that American components|fabric architecture’ ./files/ |  | Express primarily operates in as of 2022? Observation ./files/BlockchainSolana.pdf:Page 14: re- | Output | American Express operates globally with flected in the increase in performance |  | a strong presence in the United States and and strength on confidentiality. The Hy- |  | significant international operations. As of perledger Fabric architecture is shown in |  | 2022, approximately 78% of their total rev- Fig. 9. ./files/BlockchainSolana.pdf:Page |  | enues net of interest expense were gen-

[49] Table (continued)
contain information directly relevant to the |  | not exchange-listed. The company main-
15: Fig. 9. Hyperledger Fabric Architec- |  | erated from U.S. operations, while 22% ture |  | came from international activities. Their The search results indicate that the PDF file |  | largest international presence outside the ”BlockchainSolana.pdf” contains informa- |  | United States includes the United King- tion about the Hyperledger Fabric archi- |  | dom, Japan, the European Union, Aus- tecture and its main components. I should |  | tralia, Canada, and Mexico. skim through the relevant pages to identify | Context | The company operates in approximately the three main components and their roles. |  | 103 countries and territories through net-

[50] Table  | the three main components and their roles. | 103 countries and territories through net- Action input | pdfgrep -inrP –page-range 14- | work partnerships. They have a regional  | 16 ’(component|architecture)’ | structure divided into: United States,  | ./files/BlockchainSolana.pdf -C 5 | EMEA (Europe, Middle East and Africa), ... | (Results truncated here. Please refer to sup- | APAC (Asia Pacific, Australia and New  | plementary material.) | Zealand), and LACC (Latin America, Final Answer | The three main components of Hyper-ledger Fabric are: | Canada and the Caribbean). International operations are managed through their In-  | 1. Membership - Provides identification | ternational Card Services (ICS) segment. | services and allows nodes to access the system through membership services. 2. Blockchain - Provides consensus ser- ... | (Results truncated here. Please refer to sup-plementary material.)
vices for the distributed ledger.
Chaincode - Refers to the programs or smart contracts that execute on the blockchain network.
Table 3: Partial agent run showing how the original question is answered using keyword search tools.
Table 4: Computer Use Agent Query Examples - Part 1