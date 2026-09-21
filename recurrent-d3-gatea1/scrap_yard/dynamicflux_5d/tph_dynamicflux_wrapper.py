
class TPHDynamicFluxWrapper:
    """DynamicFlux wrapper for TPH (Transformerless Processing Hub) models"""
    
    def __init__(self):
        from tph_model_loader_fixed import TPHModelLoaderFixed
        
        # Load TPH model
        self.tph_loader = TPHModelLoaderFixed("/workspace/tph_persistent/demo_persistent_session_model.pth")
        self.tph_loader.load_model()
        
        print("✅ TPH model ready for DynamicFlux integration")
        
    def chat(self, message: str, max_length: int = 100) -> str:
        """Handle chat requests using TPH model"""
        try:
            response = self.tph_loader.generate_text(message, max_length=max_length)
            return response
        except Exception as e:
            return f"TPH Error: {e}"
            
    def calculate(self, expression: str) -> str:
        """Handle calculation requests - integrate with Wolfram"""
        # For now, use TPH to understand the request
        prompt = f"Calculate: {expression}"
        try:
            response = self.tph_loader.generate_text(prompt, max_length=50)
            return f"TPH Math: {response}"
        except Exception as e:
            return f"TPH Calc Error: {e}"
            
    def get_folder_state(self, layer_name: str) -> dict:
        """Get current folder layer state"""
        return self.tph_loader.folder_states.get(layer_name, {})
        
    def get_vocab_size(self) -> int:
        """Get vocabulary size"""
        return len(self.tph_loader.vocab)
        
    def get_model_info(self) -> dict:
        """Get model information"""
        return {
            "model_type": "TPH (Transformerless Processing Hub)",
            "vocab_size": len(self.tph_loader.vocab),
            "config": self.tph_loader.model_config,
            "folder_layers": list(self.tph_loader.folder_states.keys()),
            "total_parameters": sum(p.numel() for p in self.tph_loader.model.parameters())
        }

# Example usage:
if __name__ == "__main__":
    wrapper = TPHDynamicFluxWrapper()
    
    # Test chat
    response = wrapper.chat("Hello, how does TPH work?")
    print(f"Chat response: {response}")
    
    # Test calculation  
    calc_result = wrapper.calculate("2 + 2")
    print(f"Calc response: {calc_result}")
    
    # Get model info
    info = wrapper.get_model_info()
    print(f"Model info: {info}")
