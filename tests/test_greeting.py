from repo_template.core.greeting import Profile, greeting


def test_first_visit() -> None:
    assert greeting(Profile(name="Ada", visits=0)) == "Welcome, Ada."


def test_return_visit_counts_this_one() -> None:
    assert greeting(Profile(name="Ada", visits=2)) == "Welcome back, Ada (visit 3)."
