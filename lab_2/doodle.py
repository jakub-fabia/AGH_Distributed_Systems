from pydantic import BaseModel, PrivateAttr
from fastapi import FastAPI

app=FastAPI( )

class Poll(BaseModel):
    question: str = ""
    options: list[str] = []
    _votes: list[int] = PrivateAttr(default_factory=list)

    def __init__(self, **data):
        super().__init__(**data)
        self._votes = [0] * len(self.options)

polls = []

@app.post("/polls/")
async def create_poll(item: Poll):
    polls.append(item)
    return item

@app.get("/polls/")
async def read_polls():
    return polls

@app.put("/polls/{poll_id}/vote/")
async def vote(poll_id: int, option: int):
    if poll_id < 0 or poll_id >= len(polls):
        return {"error": "Invalid poll ID"}
    poll = polls[poll_id]

    if option < 0 or option >= len(poll.options):
        return {"error": "Invalid option"}
    poll._votes[option] += 1
    return {"message": f"Vote recorded for option {option} in poll {poll_id}"}

@app.get("/polls/{poll_id}/results/")
async def get_results(poll_id: int):
    if poll_id < 0 or poll_id >= len(polls):
        return {"error": "Invalid poll ID"}
    poll = polls[poll_id]
    return {"question": poll.question, "options": poll.options, "votes": poll._votes}