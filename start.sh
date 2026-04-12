#!/bin/bash

if [ -f .env ]; then
  export $(grep -v '^#' .env | xargs)
fi

uvicorn backend.main:app --reload --port 8000 &
BACKEND_PID=$!

cd frontend && npm run dev &
FRONTEND_PID=$!
cd ..

echo "backend running on http://localhost:8000"
echo "frontend running on http://localhost:3000"
echo "press ctrl+c to stop both"

trap "kill $BACKEND_PID $FRONTEND_PID" EXIT
wait
