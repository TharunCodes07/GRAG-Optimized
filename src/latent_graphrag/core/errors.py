class LatentGraphRagError(Exception):
    """Base project error."""


class DatasetFormatError(LatentGraphRagError):
    pass


class GraphImportError(LatentGraphRagError):
    pass


class SubgraphNotFoundError(LatentGraphRagError):
    pass


class NoGoldPathFoundError(LatentGraphRagError):
    pass


class RouterModelNotLoadedError(LatentGraphRagError):
    pass


class ProviderUnavailableError(LatentGraphRagError):
    pass


class ProviderConfigurationError(LatentGraphRagError):
    pass


class ProviderRequestError(LatentGraphRagError):
    pass
