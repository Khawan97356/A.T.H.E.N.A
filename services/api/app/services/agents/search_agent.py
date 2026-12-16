class SearchAgent:

    @property
    def name(self):
        return "search_agent"

    def execute(
        self,
        query: str,
    ):
        return {
            "results": []
        }