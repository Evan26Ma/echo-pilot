"""Window target profiles used by the native adapter.

The local Windows client and 云·鸣潮 are different products.  Keeping their
identity rules in separate profiles prevents a generic browser tab from being
treated as the game window.  Cloud input is available only after the user
explicitly selects the cloud profile.
"""
from dataclasses import dataclass


@dataclass(frozen=True)
class WindowProfile:
    key: str
    label: str
    title_exact: tuple[str, ...] = ()
    title_hints: tuple[str, ...] = ()
    classes: tuple[str, ...] = ()
    programs: tuple[str, ...] = ()
    min_width: int = 1280
    min_height: int = 720
    ratio_tolerance: float = .012
    allow_input: bool = True

    def matches_title(self, title: str) -> bool:
        value = (title or '').strip()
        if self.title_exact and value in self.title_exact:
            return True
        lowered = value.casefold()
        return bool(lowered and any(h.casefold() in lowered for h in self.title_hints))

    def matches_class(self, cls: str) -> bool:
        value = cls or ''
        return value in self.classes or any(value.startswith(prefix) for prefix in self.classes if prefix.endswith('_'))

    def matches_program(self, path: str) -> bool:
        name = (path or '').replace('\\', '/').rsplit('/', 1)[-1].casefold()
        return name in {p.casefold() for p in self.programs}


LOCAL = WindowProfile(
    key='local',
    label='本地鸣潮',
    title_exact=('鸣潮', 'Wuthering Waves'),
    classes=('UnrealWindow',),
    programs=('client-win64-shipping.exe', 'wuthering waves.exe'),
    min_width=1280,
    min_height=720,
    ratio_tolerance=.012,
    allow_input=True,
)

# The cloud service may be opened in Edge/Chrome, an installed PWA, or a
# vendor WebView container.  The title hint is the primary identity check and
# the process/class allow-list keeps unrelated browser tabs out.  A user must
# explicitly select this profile in the UI before input is allowed.
CLOUD = WindowProfile(
    key='cloud',
    label='云·鸣潮',
    title_hints=('云·鸣潮', '云鸣潮', 'wuthering waves cloud'),
    classes=(
        'Chrome_WidgetWin_',
        'MozillaWindowClass',
        'ApplicationFrameWindow',
        'Windows.UI.Core.CoreWindow',
        'UnrealWindow',
    ),
    programs=(
        'msedge.exe', 'chrome.exe', 'brave.exe', 'firefox.exe', 'opera.exe',
        'cloudgame.exe', 'cloudgame_client.exe', 'kurogames.exe',
        'wuthering waves cloud.exe',
    ),
    min_width=1280,
    min_height=720,
    ratio_tolerance=.012,
    allow_input=True,
)

PROFILES = {p.key: p for p in (LOCAL, CLOUD)}


def get_profile(key: str | None) -> WindowProfile:
    """Return a known target profile, defaulting to the local client."""
    return PROFILES.get(key or 'local', LOCAL)


def profile_keys() -> tuple[str, ...]:
    return tuple(PROFILES)
