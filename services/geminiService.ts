
import { GoogleGenAI } from "@google/genai";

// Fix: Add explicit types for multimodal parts.
interface TextPart {
  text: string;
}
interface InlineDataPart {
  inlineData: {
    data: string;
    mimeType: string;
  };
}
type Part = TextPart | InlineDataPart;

// Helper function to convert a File object to a base64 string
const fileToBase64 = (file: File): Promise<string> => {
    return new Promise((resolve, reject) => {
        const reader = new FileReader();
        reader.readAsDataURL(file);
        reader.onload = () => {
            // result is "data:mime/type;base64,THE_BASE_64_STRING"
            // we need to strip the prefix "data:mime/type;base64,"
            const result = reader.result as string;
            const base64String = result.split(',')[1];
            if (base64String) {
                resolve(base64String);
            } else {
                reject(new Error("Failed to read file as base64"));
            }
        };
        reader.onerror = (error) => reject(error);
    });
};

export interface GenerationParams {
  prompt: string;
  image: File;
  style: string;
  toolId: string;
  styleImage?: File | null;
}

export interface VideoGenerationParams {
    prompt: string;
    image: File;
    aspectRatio: '16:9' | '9:16';
}

export const generateVideo = async (params: VideoGenerationParams, onProgress: (message: string) => void): Promise<string> => {
    // Per Veo requirements, create a new instance right before the call to get the latest key.
    // @ts-ignore
    const ai = new GoogleGenAI({ apiKey: process.env.API_KEY });

    onProgress("Initializing video generation...");

    const { prompt, image, aspectRatio } = params;
    const base64ImageData = await fileToBase64(image);

    try {
        let operation = await ai.models.generateVideos({
            model: 'veo-3.1-fast-generate-preview',
            prompt: prompt || 'Animate this image.', // Prompt is optional
            image: {
                imageBytes: base64ImageData,
                mimeType: image.type,
            },
            config: {
                numberOfVideos: 1,
                resolution: '720p',
                aspectRatio: aspectRatio,
            }
        });

        onProgress("Processing video... This may take a few minutes.");
        let pollCount = 0;
        while (!operation.done) {
            await new Promise(resolve => setTimeout(resolve, 10000)); // Poll every 10 seconds
            pollCount++;
            onProgress(`Processing video... Still working on it (${pollCount * 10}s)`);
            operation = await ai.operations.getVideosOperation({ operation: operation });
        }

        onProgress("Finalizing video...");
        const downloadLink = operation.response?.generatedVideos?.[0]?.video?.uri;
        if (!downloadLink) {
            throw new Error("Video generation finished, but no download link was provided.");
        }

        // @ts-ignore
        const videoResponse = await fetch(`${downloadLink}&key=${process.env.API_KEY}`);
        if (!videoResponse.ok) {
            throw new Error(`Failed to download the generated video. Status: ${videoResponse.status}`);
        }
        const videoBlob = await videoResponse.blob();
        
        onProgress("Video generation complete!");
        return URL.createObjectURL(videoBlob);

    } catch (error) {
        console.error("Video generation failed:", error);
        if (error instanceof Error && error.message.includes("Requested entity was not found")) {
            throw new Error("Video generation failed. Your selected API key might be invalid or missing permissions for the Veo API. Please re-select your key and ensure it's from a GCP project with billing enabled. Learn more at ai.google.dev/gemini-api/docs/billing");
        }
        throw error;
    }
};


// Per instructions, assume process.env.API_KEY is available in the execution context.
let ai: GoogleGenAI | null = null;
try {
    // @ts-ignore
    ai = new GoogleGenAI({ apiKey: process.env.API_KEY });
} catch (e) {
    console.error("Failed to initialize GoogleGenAI. Make sure API_KEY is set in your environment.", e);
}

export const generateRender = async (params: GenerationParams): Promise<string> => {
  if (!ai) {
    throw new Error("GoogleGenAI is not initialized. Please check your API key configuration.");
  }
  
  const { prompt, image, style, toolId, styleImage } = params;

  const partsToSend: Part[] = [];

  // Convert content image
  const base64ContentData = await fileToBase64(image);
  if (!image.type.startsWith('image/')) {
      throw new Error("Invalid content file type. Please upload an image.");
  }
  const contentImagePart = {
      inlineData: { data: base64ContentData, mimeType: image.type },
  };

  if (toolId === 'style-transfer') {
      if (!styleImage) throw new Error("Style image is required for style transfer.");
      if (!styleImage.type.startsWith('image/')) {
        throw new Error("Invalid style file type. Please upload an image.");
      }
      
      const base64StyleData = await fileToBase64(styleImage);
      const styleImagePart = {
          inlineData: { data: base64StyleData, mimeType: styleImage.type },
      };
      
      let fullPrompt = 'Analyze the first image for its content and the second image for its artistic style. Generate a new image that applies the style of the second image to the content of the first image. The composition of the first image should be preserved.';
      if (prompt) {
          fullPrompt += ` Additional user instruction: "${prompt}"`;
      }

      partsToSend.push(
          contentImagePart, // First image is content
          styleImagePart,   // Second image is style
          { text: fullPrompt }
      );

  } else {
      // Standard render
      let contextPrompt = '';
      switch (toolId) {
          case 'exterior-ai':
              contextPrompt = 'generate an architectural render of a building exterior';
              break;
          case 'interior-ai':
              contextPrompt = 'generate an architectural render of an interior space';
              break;
          case '2d-to-3d':
              contextPrompt = 'generate a photorealistic 3D object render from the uploaded 2D image';
              break;
          case 'render-enhancer':
              contextPrompt = 'enhance this render, improving lighting, correcting colors, sharpening details, and increasing overall realism without changing the composition.';
              break;
          case 'upscaler':
              contextPrompt = 'upscale the image to 4K resolution, significantly enhancing details, textures, and lighting for a photorealistic result. Do not alter the core composition or subject matter.';
              break;
          default:
              contextPrompt = 'generate an architectural render based on the user prompt and image';
      }

      let fullPrompt = `Task: ${contextPrompt}.`;
      
      // Style is not applicable for enhancer or upscaler tools
      if (toolId !== 'render-enhancer' && toolId !== 'upscaler') {
        fullPrompt += ` Apply a "${style}" style.`;
      }

      if (prompt) {
        fullPrompt += ` Additional user instructions: "${prompt}".`;
      }
      
      partsToSend.push(contentImagePart);
      partsToSend.push({ text: fullPrompt });
  }

  const response = await ai.models.generateContent({
    model: 'gemini-2.5-flash-image',
    contents: { parts: partsToSend },
  });

  if (response.candidates && response.candidates.length > 0) {
      for (const part of response.candidates[0].content.parts) {
        if (part.inlineData && part.inlineData.data) {
          const base64EncodeString: string = part.inlineData.data;
          const imageUrl = `data:${part.inlineData.mimeType};base64,${base64EncodeString}`;
          return imageUrl;
        }
      }
  }
  
  const textResponse = response.text;
  if (textResponse) {
    throw new Error(`API returned a text response instead of an image: ${textResponse}`);
  }

  throw new Error("No image was generated by the API, and no text reason was provided.");
};
