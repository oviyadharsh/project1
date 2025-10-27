from fastapi import FastAPI, APIRouter, HTTPException
from dotenv import load_dotenv
from starlette.middleware.cors import CORSMiddleware
from motor.motor_asyncio import AsyncIOMotorClient
import os
import logging
from pathlib import Path
from pydantic import BaseModel, Field
from typing import List, Optional
import uuid
from datetime import datetime
import base64
from emergentintegrations.llm.chat import LlmChat, UserMessage, ImageContent

ROOT_DIR = Path(__file__).parent
load_dotenv(ROOT_DIR / '.env')

# MongoDB connection
mongo_url = os.environ.get('MONGO_URL', 'mongodb://localhost:27017')
db_name = os.environ.get('DB_NAME', 'test_database')
emergent_key = os.environ.get('EMERGENT_LLM_KEY', '')

client = AsyncIOMotorClient(mongo_url)
db = client[db_name]

# Create the main app
app = FastAPI()
api_router = APIRouter(prefix="/api")

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)

# Models
class DiagnosisRequest(BaseModel):
    image_base64: str
    symptoms: str
    
class DiagnosisResponse(BaseModel):
    disease_name: str
    confidence: str
    description: str
    recommendations: List[str]
    severity: str
    timestamp: datetime = Field(default_factory=datetime.utcnow)

class DiagnosisHistory(BaseModel):
    id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    disease_name: str
    confidence: str
    description: str
    recommendations: List[str]
    severity: str
    symptoms: str
    timestamp: datetime = Field(default_factory=datetime.utcnow)

# Helper function to analyze skin disease
async def analyze_skin_disease(image_base64: str, symptoms: str) -> dict:
    try:
        # Create a new chat instance for this analysis
        chat = LlmChat(
            api_key=emergent_key,
            session_id=f"diagnosis_{uuid.uuid4()}",
            system_message="""You are an expert dermatology AI assistant. Analyze the provided skin image and symptoms to provide a preliminary diagnosis.
            
IMPORTANT: Your response must be in valid JSON format with the following structure:
            {
                "disease_name": "Name of the most likely skin condition",
                "confidence": "High/Medium/Low",
                "description": "Brief description of the condition",
                "recommendations": ["Recommendation 1", "Recommendation 2", "Recommendation 3"],
                "severity": "Mild/Moderate/Severe"
            }
            
Common skin conditions to consider:
- Acne (inflammatory skin condition with pimples)
- Eczema/Atopic Dermatitis (red, itchy, inflamed skin)
- Psoriasis (scaly, red patches)
- Rosacea (facial redness and bumps)
- Contact Dermatitis (allergic reaction)
- Seborrheic Dermatitis (scaly patches and red skin)
- Fungal Infections (ringworm, athlete's foot)
- Vitiligo (loss of skin color)
- Hives/Urticaria (raised, itchy welts)
- Melanoma or skin cancer warning signs

Analyze carefully and provide accurate, helpful information. Always recommend consulting a dermatologist for proper diagnosis."""
        ).with_model("gemini", "gemini-2.0-flash")
        
        # Create image content from base64
        image_content = ImageContent(image_base64=image_base64)
        
        # Create user message with image and symptoms
        user_message = UserMessage(
            text=f"""Please analyze this skin condition image along with the following symptoms: {symptoms}
            
Provide your analysis in JSON format only, no additional text.""",
            file_contents=[image_content]
        )
        
        # Get response from Gemini
        response = await chat.send_message(user_message)
        logger.info(f"Gemini response: {response}")
        
        # Parse the response
        import json
        # Try to extract JSON from response
        response_text = response.strip()
        
        # Remove markdown code blocks if present
        if response_text.startswith("```json"):
            response_text = response_text[7:]
        if response_text.startswith("```"):
            response_text = response_text[3:]
        if response_text.endswith("```"):
            response_text = response_text[:-3]
        
        response_text = response_text.strip()
        
        try:
            result = json.loads(response_text)
        except json.JSONDecodeError:
            # If JSON parsing fails, try to find JSON in the text
            import re
            json_match = re.search(r'\{[^{}]*(?:\{[^{}]*\}[^{}]*)*\}', response_text, re.DOTALL)
            if json_match:
                result = json.loads(json_match.group())
            else:
                raise ValueError("Could not parse JSON from response")
        
        return result
        
    except Exception as e:
        logger.error(f"Error analyzing skin disease: {str(e)}")
        raise HTTPException(status_code=500, detail=f"Error analyzing image: {str(e)}")

# API Routes
@api_router.get("/")
async def root():
    return {"message": "Skin Disease Diagnosis API", "version": "1.0"}

@api_router.post("/diagnose", response_model=DiagnosisResponse)
async def diagnose_skin_disease(request: DiagnosisRequest):
    """Analyze skin disease from image and symptoms"""
    try:
        # Analyze the image and symptoms
        analysis = await analyze_skin_disease(request.image_base64, request.symptoms)
        
        # Create response
        diagnosis = DiagnosisResponse(
            disease_name=analysis.get("disease_name", "Unknown"),
            confidence=analysis.get("confidence", "Low"),
            description=analysis.get("description", "Unable to analyze"),
            recommendations=analysis.get("recommendations", ["Please consult a dermatologist"]),
            severity=analysis.get("severity", "Unknown")
        )
        
        # Save to database (without image to save space)
        history_item = DiagnosisHistory(
            disease_name=diagnosis.disease_name,
            confidence=diagnosis.confidence,
            description=diagnosis.description,
            recommendations=diagnosis.recommendations,
            severity=diagnosis.severity,
            symptoms=request.symptoms
        )
        await db.diagnosis_history.insert_one(history_item.dict())
        
        return diagnosis
        
    except Exception as e:
        logger.error(f"Error in diagnose endpoint: {str(e)}")
        raise HTTPException(status_code=500, detail=str(e))

@api_router.get("/history", response_model=List[DiagnosisHistory])
async def get_diagnosis_history(limit: int = 10):
    """Get diagnosis history"""
    try:
        history = await db.diagnosis_history.find().sort("timestamp", -1).limit(limit).to_list(limit)
        return [DiagnosisHistory(**item) for item in history]
    except Exception as e:
        logger.error(f"Error fetching history: {str(e)}")
        raise HTTPException(status_code=500, detail=str(e))

@api_router.get("/health")
async def health_check():
    """Health check endpoint"""
    return {"status": "healthy", "timestamp": datetime.utcnow()}

# Include router
app.include_router(api_router)

# CORS middleware
app.add_middleware(
    CORSMiddleware,
    allow_credentials=True,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)

@app.on_event("shutdown")
async def shutdown_db_client():
    client.close()
