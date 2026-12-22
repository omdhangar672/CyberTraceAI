
console.log("CyberTrace AI initialized successfully.");

async function checkServer() {

    try {
        const response = await fetch("/health");
        const result = await response.json();

        console.log("Server status:", result.status);

    } catch (error) {
        console.error("Server connection failed:", error);
    }

}

checkServer();
