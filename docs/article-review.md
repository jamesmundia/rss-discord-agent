# Article review: "I ditched the algorithm for RSS and you should too"

Source reviewed:  
https://joeyehand.com/blog/2025/01/15/i-ditched-the-algorithm-for-rssand-you-should-too/

## Key takeaways

1. Social platforms optimize engagement, not information quality, so high-value posts are diluted with noise.
2. RSS shifts control back to the user by making source choice explicit and algorithmic ranking optional.
3. Practical filtering is central: keyword filters, regex filters, minimum points/upvotes, and time-window sorting.
4. "Middleman" feeds (for example HNRSS) are useful where native RSS is limited.
5. URL-level transformations (for example Reddit search/top RSS variants) can dramatically reduce low-value posts.

## Product implications for this repo

1. Human-curated feed list is first-class input.
2. Ranking should optimize relevance, not engagement.
3. Output should be periodic digests, not constant interruptions.
4. Feed-specific constraints should be configurable (for example points threshold for HNRSS-like sources).
5. Feedback should be explicit and inspectable (`like` / `dislike` updates).
6. Filtering and selection logic should be auditable (simple scoring + AI assist).

## Architecture decisions derived from the article

1. Start with RSS as the trusted data plane.
2. Add AI as a ranking helper, not as a source oracle.
3. Maintain transparent preference weights in DynamoDB.
4. Send to a private Discord channel to keep the loop lightweight and personal.
