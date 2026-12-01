"""The swipe app: judging tracks by their clips on a phone (idea #1148).

A feature module, off unless enabled. ``answers`` is the pure half of what each
phone answered, the batch it sends and the latest wins rule; ``store`` the
library's record of them; ``clip_start`` where a track's clip begins. Empty of
imports, so the registry's lazy import stays lazy (KTD7).
"""
