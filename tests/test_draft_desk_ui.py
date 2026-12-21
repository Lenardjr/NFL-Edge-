"""Streamlit app test: live widgets on standalone historical page."""
from streamlit.testing.v1 import AppTest
from pathlib import Path
at=AppTest.from_file(str(Path("pages/1_Draft_Desk.py")),default_timeout=60).run()
assert not at.exception,at.exception
def button(label):return next(x for x in at.button if x.label==label)
button("Mock to round 2").click().run()
assert not at.exception,at.exception
assert any(x.label=="On the clock" and x.value=="You" for x in at.metric)
assert any(x.label=="Overall pick" and x.value=="11" for x in at.metric)
next(x for x in at.radio if x.label=="Target position").set_value("RB").run()
assert not at.exception,at.exception
assert any(x.label=="Player A" for x in at.selectbox)
assert any(x.label=="Player B" for x in at.selectbox)
# select raw IDs from the archived board; selectbox options use formatted labels
a=next(x for x in at.selectbox if x.label=="Player A")
a.set_value(5706).run()
assert not at.exception,at.exception
b=next(x for x in at.selectbox if x.label=="Player B")
b.set_value(4873).run()
assert not at.exception,at.exception
assert any(x.label=="Draft Chase Brown" for x in at.button)
assert any(x.label=="Draft Chuba Hubbard" for x in at.button)
button("Draft Chase Brown").click().run()
assert not at.exception,at.exception
assert any(x.label=="Overall pick" and x.value=="12" for x in at.metric)
button("Undo last pick").click().run()
assert not at.exception,at.exception
assert any(x.label=="Overall pick" and x.value=="11" for x in at.metric)
print("DRAFT_DESK_UI_INTERACTION_TESTS_PASS")
