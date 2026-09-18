"""MetaQA-specific mapping from annotated roles to directed KB relations."""

ROLE_RELATIONS = {
    "actor": "STARRED_ACTORS",
    "director": "DIRECTED_BY",
    "writer": "WRITTEN_BY",
    "genre": "HAS_GENRE",
    "language": "IN_LANGUAGE",
    "year": "RELEASE_YEAR",
    "tag": "HAS_TAGS",
    "tags": "HAS_TAGS",
    "imdbrating": "HAS_IMDB_RATING",
    "imdbvotes": "HAS_IMDB_VOTES",
}


def directed_relations(question_type: str) -> list[tuple[str, str]]:
    roles = question_type.split("_to_")
    result = []
    for left, right in zip(roles, roles[1:]):
        if left == "movie" and right in ROLE_RELATIONS:
            result.append((ROLE_RELATIONS[right], "out"))
        elif right == "movie" and left in ROLE_RELATIONS:
            result.append((ROLE_RELATIONS[left], "in"))
        else:
            return []
    return result
