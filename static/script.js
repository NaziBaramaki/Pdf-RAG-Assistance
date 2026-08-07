async function askQuestion() {

    const question =
        document.getElementById("question").value;

    const answerDiv =
        document.getElementById("answer");

    const loading =
        document.getElementById("loading");

    if (!question.trim()) {
        answerDiv.innerHTML = "Please enter a question.";
        return;
    }

    loading.style.display = "block";
    answerDiv.innerHTML = "";

    try {

        const response = await fetch("/ask", {
            method: "POST",
            headers: {
                "Content-Type": "application/json"
            },
            body: JSON.stringify({
                question: question
            })
        });

        const data = await response.json();

        answerDiv.innerHTML = data.answer;

    } catch (error) {

        answerDiv.innerHTML =
            "Error connecting to the server.";

        console.error(error);

    } finally {

        loading.style.display = "none";

    }
}