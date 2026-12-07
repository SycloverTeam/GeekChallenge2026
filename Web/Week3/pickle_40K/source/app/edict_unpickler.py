import io
import pickle


_CORE_RELICS = (
    "DispatchOrder",
    "ServitorMemo",
    "ArchiveFragment",
)

_ADMINISTRATUM_RELICS = (
    "PuritySeal",
    "VoxPacket",
    "MissionCache",
    "SanctionedReport",
    "RouteCipher",
)


class EdictUnpickler(pickle.Unpickler):
    REGISTERED_RELICS = {("app.relics", name) for name in _CORE_RELICS + _ADMINISTRATUM_RELICS}

    def find_class(self, module: str, name: str):
        if (module, name) in self.REGISTERED_RELICS:
            return super().find_class(module, name)
        raise pickle.UnpicklingError(f"unregistered relic type: {module}.{name}")


def load_relic(raw: bytes):
    return EdictUnpickler(io.BytesIO(raw)).load()
