define e = Character("Eileen")

label start:
    scene black
    e "Welcome to the test game."
    e "This sentence has a {b}bold{/b} word and a [name] variable."
    menu:
        "Open the door":
            e "The door is open now."
        "Stay here":
            e "You decided to stay."
    "The end of the story."
    return
