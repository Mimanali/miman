
import React, { useState, useRef, useEffect } from 'react';
import { AITool, Render } from '../../types';
import Card from '../ui/Card';
import Button from '../ui/Button';
import { generateRender, generateVideo } from '../../services/geminiService';
import { ArrowUpTrayIcon, PhotoIcon, ArrowDownTrayIcon, CubeIcon, FilmIcon, SparklesIcon } from '../ui/icons';
import ImageCompareSlider from '../ui/ImageCompareSlider';

interface AIToolInterfaceProps {
  tool: AITool;
  onAddRender: (renderData: Omit<Render, 'id' | 'createdAt'>) => void;
}

const AIToolInterface: React.FC<AIToolInterfaceProps> = ({ tool, onAddRender }) => {
    const [prompt, setPrompt] = useState<string>('');
    const [style, setStyle] = useState<string>('Photorealistic');
    const [aspectRatio, setAspectRatio] = useState<'16:9' | '9:16'>('16:9');
    
    const [imageFile, setImageFile] = useState<File | null>(null);
    const [imagePreview, setImagePreview] = useState<string | null>(null);
    
    const [styleImageFile, setStyleImageFile] = useState<File | null>(null);
    const [styleImagePreview, setStyleImagePreview] = useState<string | null>(null);

    const [generatedImage, setGeneratedImage] = useState<string | null>(null);
    const [generatedVideo, setGeneratedVideo] = useState<string | null>(null);
    const [isLoading, setIsLoading] = useState<boolean>(false);
    const [loadingMessage, setLoadingMessage] = useState<string>('');
    const [error, setError] = useState<string | null>(null);
    
    const [isDownloadMenuOpen, setDownloadMenuOpen] = useState(false);
    const [apiKeySelected, setApiKeySelected] = useState<boolean | null>(null);
    
    const downloadMenuRef = useRef<HTMLDivElement>(null);

    const isStyleTransfer = tool.id === 'style-transfer';
    const is2DTo3D = tool.id === '2d-to-3d';
    const isAnimator = tool.id === 'image-animator';
    const isUpscaler = tool.id === 'upscaler';
    const isRenderEnhancer = tool.id === 'render-enhancer';

    useEffect(() => {
        if (isAnimator) {
            // @ts-ignore
            if (window.aistudio && typeof window.aistudio.hasSelectedApiKey === 'function') {
                const checkKey = async () => {
                    // @ts-ignore
                    const hasKey = await window.aistudio.hasSelectedApiKey();
                    setApiKeySelected(hasKey);
                };
                checkKey();
            } else {
                setApiKeySelected(true); // Fallback for non-aistudio environments
            }
        } else {
            setApiKeySelected(true); // Other tools don't need this check
        }
    }, [tool.id, isAnimator]);

    useEffect(() => {
        const handleClickOutside = (event: MouseEvent) => {
            if (downloadMenuRef.current && !downloadMenuRef.current.contains(event.target as Node)) {
                setDownloadMenuOpen(false);
            }
        };
        document.addEventListener('mousedown', handleClickOutside);
        return () => document.removeEventListener('mousedown', handleClickOutside);
    }, []);

    const handleFileChange = (event: React.ChangeEvent<HTMLInputElement>) => {
        const file = event.target.files?.[0];
        if (file) {
            setImageFile(file);
            const reader = new FileReader();
            reader.onloadend = () => setImagePreview(reader.result as string);
            reader.readAsDataURL(file);
            setGeneratedImage(null);
            setGeneratedVideo(null);
        }
    };

    const handleStyleFileChange = (event: React.ChangeEvent<HTMLInputElement>) => {
        const file = event.target.files?.[0];
        if (file) {
            setStyleImageFile(file);
            const reader = new FileReader();
            reader.onloadend = () => setStyleImagePreview(reader.result as string);
            reader.readAsDataURL(file);
            setGeneratedImage(null);
        }
    };

    const handleSelectKey = async () => {
        // @ts-ignore
        if (window.aistudio && typeof window.aistudio.openSelectKey === 'function') {
            // @ts-ignore
            await window.aistudio.openSelectKey();
            setApiKeySelected(true); // Assume success to mitigate race conditions
        }
    };
    
    const handleGenerate = async () => {
        setError(null);
        setIsLoading(true);

        if (isAnimator) {
            if (!imageFile || !imagePreview) {
                setError('Please upload an image to animate.');
                setIsLoading(false);
                return;
            }
            setGeneratedVideo(null);
            try {
                const resultUrl = await generateVideo({ prompt, image: imageFile, aspectRatio }, setLoadingMessage);
                setGeneratedVideo(resultUrl);
                onAddRender({ url: resultUrl, type: 'video', prompt, toolName: tool.name, inputUrl: imagePreview });
            } catch (err) {
                const errorMessage = err instanceof Error ? err.message : 'An unknown error occurred.';
                setError(`Generation failed: ${errorMessage}`);
                if (errorMessage.includes("selected API key might be invalid")) {
                    setApiKeySelected(false);
                }
            } finally {
                setIsLoading(false);
                setLoadingMessage('');
            }
        } else { // Image generation logic
            if (!imageFile) {
                 setError('Please upload an image.');
                 setIsLoading(false);
                 return;
            }
             if (isStyleTransfer && !styleImageFile) {
                setError('Please upload both a content and a style image.');
                setIsLoading(false);
                return;
            }

            setGeneratedImage(null);
            try {
                const resultUrl = await generateRender({ prompt, image: imageFile, style, toolId: tool.id, styleImage: styleImageFile });
                setGeneratedImage(resultUrl);
                onAddRender({ url: resultUrl, type: 'image', prompt, toolName: tool.name, inputUrl: imagePreview! });
            } catch (err) {
                const errorMessage = err instanceof Error ? err.message : 'An unknown error occurred.';
                setError(`Generation failed: ${errorMessage}`);
            } finally {
                setIsLoading(false);
            }
        }
    };

    const handleDownload = () => {
        const mediaUrl = generatedVideo || generatedImage;
        if (!mediaUrl) return;

        const extension = generatedVideo ? 'mp4' : 'png';
        const link = document.createElement('a');
        link.href = mediaUrl;
        const fileName = `${tool.id}-${prompt.slice(0, 20).replace(/\s+/g, '_') || 'generation'}.${extension}`;
        link.download = fileName;
        document.body.appendChild(link);
        link.click();
        document.body.removeChild(link);
        setDownloadMenuOpen(false);
    };

    const handleDownloadPlaceholder = (format: 'OBJ' | 'FBX') => {
        const fileContent = `# Placeholder for ${format} model\n# Generation Details:\n# Tool: ${tool.name}\n# Prompt: ${prompt}\n# Style: ${style}\n# Timestamp: ${new Date().toISOString()}`;
        const blob = new Blob([fileContent], { type: 'text/plain' });
        const url = URL.createObjectURL(blob);
        const link = document.createElement('a');
        const fileName = `${tool.id}-${prompt.slice(0, 20).replace(/\s+/g, '_') || 'render'}.${format.toLowerCase()}`;
        link.href = url;
        link.download = fileName;
        document.body.appendChild(link);
        link.click();
        document.body.removeChild(link);
        URL.revokeObjectURL(url);
        setDownloadMenuOpen(false);
    }

    const promptRequired = !isAnimator && !isStyleTransfer && !isUpscaler && !isRenderEnhancer;
    const isGenerateDisabled = isLoading || !imageFile || (isStyleTransfer && !styleImageFile) || (promptRequired && !prompt);

    const getUploadText = () => {
        if (imageFile) return `Selected: ${imageFile.name}`;
        if (isStyleTransfer) return "Upload Content Image";
        if (is2DTo3D) return "Upload 2D sketch or image";
        if (isAnimator) return "Upload an image to animate";
        if (isUpscaler) return "Upload a low-resolution image to upscale";
        return "Upload a sketch, plan, or model";
    };

    const getPlaceholderText = () => {
        if (isStyleTransfer) return 'e.g., Make it look like a Van Gogh painting...';
        if (is2DTo3D) return 'e.g., A vintage leather armchair, studio lighting...';
        if (isAnimator) return 'e.g., A gentle breeze rustles the leaves (optional)';
        if (isUpscaler) return 'e.g., Enhance the lighting, sharpen the edges... (optional)';
        return `e.g., A futuristic skyscraper with cascading gardens...`;
    };

    const getButtonText = () => {
        const costText = tool.cost === 'Free' ? 'Free' : `${tool.cost} Credits`;
        const actionText = isUpscaler ? 'Upscale' : 'Generate';
        return `${actionText} (${costText})`;
    }

    if (isAnimator && apiKeySelected === false) {
        return (
            <div className="flex items-center justify-center h-full">
                <Card className="max-w-lg text-center p-8">
                    <FilmIcon className="w-16 h-16 mx-auto text-brand-blue-500 mb-4" />
                    <h2 className="text-2xl font-bold text-slate-800 dark:text-slate-100">API Key Required for Veo</h2>
                    <p className="text-slate-500 dark:text-slate-400 mt-2">
                        To use the "Animate with Veo" tool, you need to select an API key from a paid Google Cloud project. Video generation is a premium feature.
                    </p>
                    <p className="text-xs text-slate-400 dark:text-slate-500 mt-4">
                        For more details on billing, visit <a href="https://ai.google.dev/gemini-api/docs/billing" target="_blank" rel="noopener noreferrer" className="underline hover:text-brand-blue-500 dark:hover:text-brand-blue-400">ai.google.dev/gemini-api/docs/billing</a>.
                    </p>
                    <Button onClick={handleSelectKey} className="mt-6">
                        <SparklesIcon className="w-5 h-5 mr-2" /> Select API Key
                    </Button>
                    {error && <p className="text-red-500 dark:text-red-400 text-sm mt-4 text-center">{error}</p>}
                </Card>
            </div>
        );
    }

    return (
        <div className="flex flex-col lg:flex-row gap-8 h-full">
            <div className="lg:w-1/3 xl:w-1/4 flex flex-col gap-6">
                <header>
                    <h1 className="text-3xl font-bold text-slate-900 dark:text-slate-100">{tool.name}</h1>
                    <p className="text-slate-600 dark:text-slate-400 mt-1">{tool.description}</p>
                </header>

                <Card className="p-4">
                    <label htmlFor="file-upload" className="cursor-pointer">
                        <div className="border-2 border-dashed border-slate-300 dark:border-slate-600 rounded-lg p-8 text-center hover:border-brand-blue-500 transition-colors">
                            <ArrowUpTrayIcon className="w-10 h-10 mx-auto text-slate-400 dark:text-slate-500"/>
                            <p className="mt-2 text-sm text-slate-500 dark:text-slate-400">{getUploadText()}</p>
                            <p className="text-xs text-slate-400 dark:text-slate-500">PNG, JPG up to 10MB</p>
                        </div>
                    </label>
                    <input id="file-upload" name="file-upload" type="file" className="sr-only" onChange={handleFileChange} accept="image/png, image/jpeg" />
                </Card>

                {isStyleTransfer && (
                    <Card className="p-4">
                        <label htmlFor="style-file-upload" className="cursor-pointer">
                            <div className="border-2 border-dashed border-slate-300 dark:border-slate-600 rounded-lg p-8 text-center hover:border-brand-blue-500 transition-colors">
                                <ArrowUpTrayIcon className="w-10 h-10 mx-auto text-slate-400 dark:text-slate-500"/>
                                <p className="mt-2 text-sm text-slate-500 dark:text-slate-400">{styleImageFile ? `Selected: ${styleImageFile.name}` : "Upload Style Image"}</p>
                                <p className="text-xs text-slate-400 dark:text-slate-500">PNG, JPG up to 10MB</p>
                            </div>
                        </label>
                        <input id="style-file-upload" name="style-file-upload" type="file" className="sr-only" onChange={handleStyleFileChange} accept="image/png, image/jpeg" />
                    </Card>
                )}

                <Card className="p-4 flex flex-col gap-4">
                    <div>
                        <label htmlFor="prompt" className="block text-sm font-medium text-slate-700 dark:text-slate-300 mb-2">{isStyleTransfer || isAnimator || isUpscaler || isRenderEnhancer ? 'Creative Direction (Optional)' : 'Prompt'}</label>
                        <textarea id="prompt" rows={isAnimator ? 2 : 4} value={prompt} onChange={(e) => setPrompt(e.target.value)} className="w-full bg-slate-50 dark:bg-brand-dark-900 border border-slate-300 dark:border-slate-700 rounded-lg p-2 focus:ring-2 focus:ring-brand-blue-500 focus:outline-none transition" placeholder={getPlaceholderText()} />
                    </div>
                    {isAnimator && (
                         <div>
                            <label className="block text-sm font-medium text-slate-700 dark:text-slate-300 mb-2">Aspect Ratio</label>
                            <div className="grid grid-cols-2 gap-2">
                                {(['16:9', '9:16'] as const).map(ratio => (
                                    <button key={ratio} onClick={() => setAspectRatio(ratio)} className={`p-2 rounded-md text-sm border transition-colors ${aspectRatio === ratio ? 'bg-brand-blue-600 border-brand-blue-500 text-white' : 'bg-slate-50 dark:bg-brand-dark-900 border-slate-300 dark:border-slate-700 hover:border-slate-400 dark:hover:border-slate-500'}`}>
                                        {ratio} {ratio === '16:9' ? ' (Landscape)' : ' (Portrait)'}
                                    </button>
                                ))}
                            </div>
                        </div>
                    )}
                    {!isStyleTransfer && !isAnimator && !isUpscaler && !isRenderEnhancer && (
                        <div>
                            <label htmlFor="style" className="block text-sm font-medium text-slate-700 dark:text-slate-300 mb-2">Style</label>
                            <select id="style" value={style} onChange={(e) => setStyle(e.target.value)} className="w-full bg-slate-50 dark:bg-brand-dark-900 border border-slate-300 dark:border-slate-700 rounded-lg p-2 focus:ring-2 focus:ring-brand-blue-500 focus:outline-none transition">
                                <option>Photorealistic</option>
                                <option>Cinematic</option>
                                <option>Concept Art</option>
                                <option>Watercolor</option>
                                <option>Minimalist</option>
                            </select>
                        </div>
                    )}
                </Card>
                
                {error && <p className="text-red-500 dark:text-red-400 text-sm text-center">{error}</p>}

                <Button onClick={handleGenerate} isLoading={isLoading} disabled={isGenerateDisabled}>
                    {isLoading ? (loadingMessage || 'Generating...') : getButtonText()}
                </Button>
            </div>

            <div className="flex-1 lg:w-2/3 xl:w-3/4">
                <Card className="h-full w-full flex items-center justify-center p-4 relative overflow-hidden">
                    {!imagePreview && !generatedImage && !generatedVideo && !isLoading && (
                        <div className="text-center text-slate-500 dark:text-slate-500">
                            {isAnimator ? <FilmIcon className="w-24 h-24 mx-auto" /> : <PhotoIcon className="w-24 h-24 mx-auto" />}
                            <p>Your generated {isAnimator ? 'video' : 'render'} will appear here</p>
                        </div>
                    )}
                    
                    {imagePreview && !generatedImage && !generatedVideo && !isLoading && (
                        <img src={imagePreview} alt="Uploaded preview" className="max-h-full max-w-full object-contain rounded-lg"/>
                    )}

                    {isLoading && (
                        <div className="absolute inset-0 bg-white/50 dark:bg-brand-dark-800/50 flex flex-col items-center justify-center animate-pulse">
                            <div className="w-16 h-16 border-4 border-dashed rounded-full animate-spin border-brand-blue-500"></div>
                            <p className="mt-4 text-slate-700 dark:text-slate-300">{loadingMessage || 'Generating your vision...'}</p>
                        </div>
                    )}

                    {(generatedImage || generatedVideo) && !isLoading && (
                        <div className="h-full w-full">
                            {generatedImage && imagePreview ? (
                                <ImageCompareSlider 
                                    beforeImage={imagePreview}
                                    afterImage={generatedImage}
                                />
                            ) : generatedImage ? (
                                <img src={generatedImage} alt="Generated render" className="max-h-full max-w-full object-contain rounded-lg mx-auto"/>
                            ) : null}

                            {generatedVideo && <video src={generatedVideo} controls autoPlay loop className="max-h-full max-w-full object-contain rounded-lg mx-auto"/>}
                            
                            <div ref={downloadMenuRef} className="absolute bottom-4 right-4">
                                <button onClick={() => setDownloadMenuOpen(prev => !prev)} className="bg-slate-800/70 dark:bg-brand-dark-900/70 text-white hover:bg-brand-blue-600 backdrop-blur-sm p-3 rounded-full transition-colors duration-200" title="Download Options">
                                    <ArrowDownTrayIcon className="w-6 h-6"/>
                                </button>
                                {isDownloadMenuOpen && (
                                    <div className="absolute bottom-full right-0 mb-2 w-48 bg-white dark:bg-brand-dark-800 border border-slate-200 dark:border-slate-700 rounded-lg shadow-xl py-1 z-10">
                                        <button onClick={handleDownload} className="flex items-center w-full text-left px-4 py-2 text-sm text-slate-800 dark:text-slate-200 hover:bg-slate-100 dark:hover:bg-brand-blue-600/50 transition-colors">
                                            {generatedVideo ? <FilmIcon className="w-4 h-4 mr-3" /> : <PhotoIcon className="w-4 h-4 mr-3" />}
                                            Download {generatedVideo ? 'MP4' : 'PNG'}
                                        </button>
                                        {is2DTo3D && (
                                            <>
                                                <div className="my-1 border-t border-slate-200 dark:border-slate-700"></div>
                                                <button onClick={() => handleDownloadPlaceholder('OBJ')} className="flex items-center w-full text-left px-4 py-2 text-sm text-slate-800 dark:text-slate-200 hover:bg-slate-100 dark:hover:bg-brand-blue-600/50 transition-colors">
                                                    <CubeIcon className="w-4 h-4 mr-3" /> Download OBJ
                                                </button>
                                                <button onClick={() => handleDownloadPlaceholder('FBX')} className="flex items-center w-full text-left px-4 py-2 text-sm text-slate-800 dark:text-slate-200 hover:bg-slate-100 dark:hover:bg-brand-blue-600/50 transition-colors">
                                                    <CubeIcon className="w-4 h-4 mr-3" /> Download FBX
                                                </button>
                                            </>
                                        )}
                                    </div>
                                )}
                            </div>
                        </div>
                    )}
                </Card>
            </div>
        </div>
    );
};

export default AIToolInterface;
