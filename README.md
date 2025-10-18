# AI Resume Generator

This project is an AI-powered resume generator that helps users optimize their job applications by analyzing job descriptions, matching resumes, and generating tailored cover letters. The application utilizes the AgentRouter API for analyzing job descriptions and resumes.

## Project Structure

```
ai-resume-generator
├── app
│   └── Hireready.py       # Main logic for the AI resume generator
├── .env                    # Environment variables, including API keys
├── requirements.txt        # Project dependencies
└── README.md               # Project documentation
```

## Installation

1. Clone the repository:
   ```
   git clone <repository-url>
   cd ai-resume-generator
   ```

2. Create a virtual environment (optional but recommended):
   ```
   python -m venv venv
   source venv/bin/activate  # On Windows use `venv\Scripts\activate`
   ```

3. Install the required packages:
   ```
   pip install -r requirements.txt
   ```

4. Set up your environment variables:
   - Create a `.env` file in the root directory and add your AgentRouter API key:
     ```
     AGENTROUTER_API_KEY=your_api_key_here
     ```

## Usage

1. Run the application:
   ```
   streamlit run app/Hireready.py
   ```

2. Follow the instructions in the web interface to upload your resume and paste the job description.

## Features

- **Resume Analysis**: Upload your resume in PDF or DOCX format and analyze it against job descriptions.
- **Job Description Analysis**: Paste job descriptions to extract key requirements and skills.
- **Cover Letter Generation**: Generate personalized cover letters based on job and resume analysis.
- **ATS Optimization**: Get recommendations for optimizing your resume for Applicant Tracking Systems (ATS).

## Contributing

Contributions are welcome! Please open an issue or submit a pull request for any enhancements or bug fixes.

## License

This project is licensed under the MIT License. See the LICENSE file for more details.