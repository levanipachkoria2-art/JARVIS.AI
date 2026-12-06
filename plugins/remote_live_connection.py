def register():
    return {
        "title": "Live Update Connection",
        "description": "GitHub synchronization is connected. New trusted remote_*.py modules published to the JARVIS live-updates branch are downloaded automatically and loaded without restarting JARVIS.",
        "action_text": "Connection status",
        "run": lambda: "The live updater checks GitHub once every 60 seconds. Module refresh in JARVIS runs independently.",
    }
}
